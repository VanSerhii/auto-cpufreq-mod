"""Power limits and the turbo multiplier: everything beyond the stock settings
that Linux can change while it runs, and the way back.

Nothing here survives a restart of the computer. Voltages are never raised.
A register is written only when the processor itself reports that it may be.
"""
import errno
import json
import logging
import os
import re

from .cpu import CPU_DIR
from .msr import Msr
from .volts import DEEPEST, MODELS, Volts, lowered

log = logging.getLogger("auto-cpufreq-mod")

POWERCAP = "/sys/class/powercap"
LOCKDOWN = "/sys/kernel/security/lockdown"
PSTATE_STATUS = f"{CPU_DIR}/intel_pstate/status"
PLATFORM_INFO = 0xCE       # Bit 28: the turbo ratios can be programmed.
# Locked models set bit 28 as well, for example a real i5-7500T: they accept
# lower ratios only. Intel unlocks K, KF, KS, HK, HX, X, XE and a few others.
UNLOCKED = re.compile(r"\d(K|KF|KS|HK|HX|X|XE|C)\b|G3258")
TURBO_RATIO_LIMIT = 0x1AD  # Eight bytes, each a multiplier of 100 MHz.

POWER_KEYS = {"long_term": "pl1", "short_term": "pl2"}
POWER_ROOM = 1.5    # Up to one and a half times what the maker has set.
MAX_STEPS = 8       # Of 100 MHz above the stock turbo.
VOLTS_CHECK = 15    # The mailbox is asked again after this many ticks.


def raised(ratios, steps):
    """Each used byte of the register plus the same number of steps."""
    result = 0
    for index in range(8):
        ratio = ratios >> (8 * index) & 0xFF
        result |= (min(0xFF, ratio + steps) if ratio else 0) << (8 * index)
    return result


class Overclock:
    def __init__(self, fs, cpu, marker, msr=None, is_no_limit=None):
        self.fs, self.cpu = fs, cpu
        self.is_no_limit = is_no_limit or (lambda watts: watts >= 500)
        self.marker = marker  # Exists while something is changed.
        self.msr = msr or Msr(fs)
        self.applied = {}
        self.recovered = False
        self.packages = self._packages()
        self.volts, self.stock_volts, self.volts_reason = None, {}, "off"
        self._volts_now, self._volts_age = 0, 0
        self._recover()
        self._find_power()
        self._find_ratio()

    # ---- detection -----------------------------------------------------

    def _recover(self):
        """The marker was left behind: the computer or the service has died with
        changed limits. Put the stock values back."""
        try:
            stock = json.loads(self.marker.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.recovered = self.marker.exists()
        else:
            self.recovered = True
            for path, value in stock.get("power", {}).items():
                self._write_power(path, value)
            for cpu, value in stock.get("ratio", {}).items():
                self._write_ratio(int(cpu), value)
            if stock.get("volts"):
                Volts(self.msr, self.packages).write(stock["volts"])
        self.marker.unlink(missing_ok=True)

    def _packages(self):
        """One CPU of each package: its registers are shared by all cores."""
        found = {}
        for cpu in self.cpu.online:
            package = self.fs.read(
                f"{CPU_DIR}/cpu{cpu}/topology/physical_package_id", "0")
            found.setdefault(package, cpu)
        return list(found.values())

    def _forbidden(self):
        return "[none]" not in (self.fs.read(LOCKDOWN) or "[none]")

    def find_volts(self):
        """Only after the risk has been accepted, because even the question
        needs a write to the processor."""
        if self.volts:
            return
        if self.cpu.vendor != "Intel":
            self.volts_reason = "amd"
        elif self.cpu.family != "6" or self.cpu.model_number not in MODELS:
            self.volts_reason = "model"
        elif self._forbidden():
            self.volts_reason = "secure-boot"
        else:
            volts = Volts(self.msr, self.packages)
            stock = volts.read()
            if stock and volts.works(stock):
                self.volts, self.stock_volts, self.volts_reason = volts, stock, ""
            else:
                self.volts_reason = "locked"
                log.info("Core voltage: %s", "a change has no effect" if stock
                         else "the processor does not answer")

    def _find_power(self):
        self.power, self.limits, self.power_reason = {}, {}, ""
        for zone in self.fs.glob(f"{POWERCAP}/intel-rapl*:*"):
            if not self.fs.read(f"{zone}/name", "").startswith("package"):
                continue
            for index in range(3):
                key = POWER_KEYS.get(self.fs.read(f"{zone}/constraint_{index}_name"))
                path = f"{zone}/constraint_{index}_power_limit_uw"
                stock = self.fs.read_int(path)
                if not key or not stock:
                    continue
                if self.is_no_limit(stock / 1e6):
                    self.power_reason = "unlimited"
                    continue
                # Writing the present value changes nothing, but it fails when
                # the firmware has locked the register.
                if not self._write_power(path, stock):
                    self.power_reason = "locked"
                    continue
                self.power[path] = (key, stock)
        for key in ("pl1", "pl2"):
            stock = [s for k, s in self.power.values() if k == key]
            if stock:
                watts = round(max(stock) / 1e6)
                self.limits[key] = {"stock": watts, "high": round(watts * POWER_ROOM)}
        if self.limits:
            self.power_reason = ""
        elif not self.power_reason:
            self.power_reason = "amd" if self.cpu.vendor != "Intel" else "missing"

    def _find_ratio(self):
        self.ratios, self.ratio_reason = {}, ""
        if self.cpu.vendor != "Intel":
            self.ratio_reason = "amd"
            return
        if self.cpu.driver not in ("intel_pstate", "intel_cpufreq"):
            self.ratio_reason = "missing"
            return
        for cpu in self.packages:
            info = self.msr.read(cpu, PLATFORM_INFO)
            ratios = self.msr.read(cpu, TURBO_RATIO_LIMIT)
            if info is None or not ratios:
                self.ratio_reason = "missing"
            elif not info >> 28 & 1 or not UNLOCKED.search(self.cpu.model):
                self.ratio_reason = "locked"
            elif self._forbidden():
                self.ratio_reason = "secure-boot"
            else:
                self.ratios[cpu] = ratios
        if self.ratio_reason:
            self.ratios = {}

    def describe(self):
        top = max((r >> (8 * i) & 0xFF for r in self.ratios.values() for i in range(8)),
                  default=0)
        return {
            "power": self.limits,
            "power_reason": self.power_reason,
            "steps": MAX_STEPS if self.ratios else 0,
            "stock_khz": top * 100_000,
            "ratio_reason": self.ratio_reason,
            "volts": DEEPEST if self.volts else 0,
            "volts_reason": self.volts_reason,
        }

    def possible(self, values):
        """Saved values without those that this computer does not offer."""
        good = dict(values)
        for key in values:
            try:
                self.check({key: values[key]} if key != "pl1" else
                           {k: values[k] for k in ("pl1", "pl2") if k in values})
            except ValueError:
                del good[key]
        return good

    def check(self, values):
        """Raises ValueError for what this processor does not offer."""
        for key, value in values.items():
            if key == "steps":
                if value and not self.ratios:
                    raise ValueError("The multiplier of this processor is locked")
                continue
            if key == "uv":
                if value and not self.volts:
                    raise ValueError("The voltage cannot be changed here")
                if value > DEEPEST:
                    raise ValueError(f"uv: must be from 0 to {DEEPEST} mV")
                continue
            limit = self.limits.get(key)
            if limit is None:
                raise ValueError(f"{key}: this limit cannot be changed here")
            if not limit["stock"] <= value <= limit["high"]:
                raise ValueError(
                    f"{key}: must be from {limit['stock']} to {limit['high']} W")
        short = values.get("pl2", self.limits.get("pl2", {}).get("stock"))
        if short is not None and short < values.get("pl1", 0):
            raise ValueError("pl2 must not be lower than pl1")

    # ---- control -------------------------------------------------------

    def apply(self, values):
        """Put these values in force; {} is the stock state. Returns problems."""
        if not values and not self.applied:
            return []
        problems = []
        if values and not self.marker.exists():
            self._mark()  # Before the first change, so that a crash is noticed.
        for path, (key, stock) in self.power.items():
            wanted = max(stock, int(values.get(key, 0) * 1e6))
            # The kernel rounds to parts of a watt.
            if abs((self.fs.read_int(path) or 0) - wanted) > 500_000 and not (
                    self._write_power(path, wanted)):
                problems.append(f"{path}: not accepted")
        problems += self._apply_volts(values.get("uv", 0))
        changed = False
        for cpu, stock in self.ratios.items():
            wanted = raised(stock, values.get("steps", 0))
            if self.msr.read(cpu, TURBO_RATIO_LIMIT) != wanted:
                changed = True
                if not self._write_ratio(cpu, wanted):
                    problems.append("turbo multiplier: not accepted")
        if changed:
            self._reload_driver()
        if values or not problems:  # Else try again to go back on the next tick.
            self.applied = dict(values)
        if not values and not problems:
            self.marker.unlink(missing_ok=True)
        return problems

    def _apply_volts(self, wanted):
        if not self.volts:
            return []
        self._volts_age += 1
        # Sleep brings the stock voltage back, so look again now and then.
        stale = wanted and self._volts_age >= VOLTS_CHECK
        if wanted == self._volts_now and not stale:
            return []
        self._volts_age = 0
        offsets = lowered(self.stock_volts, wanted)
        if stale and self.volts.read() == offsets:
            return []
        if self.volts.write(offsets):
            self._volts_now = wanted
            return []
        self._volts_now = None  # Unknown: try again on the next tick.
        return ["core voltage: not accepted"]

    def _mark(self):
        self.marker.parent.mkdir(parents=True, exist_ok=True)
        with open(self.marker, "w", encoding="utf-8") as stream:
            json.dump({"power": {p: s for p, (_k, s) in self.power.items()},
                       "ratio": self.ratios, "volts": self.stock_volts}, stream)
            stream.flush()
            os.fsync(stream.fileno())
        folder = os.open(self.marker.parent, os.O_RDONLY)
        try:
            os.fsync(folder)  # The name must survive a sudden crash as well.
        finally:
            os.close(folder)

    def _write_power(self, path, value):
        try:
            self.fs.write(path, value)
        except OSError:
            return False
        return abs((self.fs.read_int(path) or 0) - value) <= 500_000

    def _write_ratio(self, cpu, value):
        try:
            self.msr.write(cpu, TURBO_RATIO_LIMIT, value)
        except OSError:
            return False
        return self.msr.read(cpu, TURBO_RATIO_LIMIT) == value

    def _reload_driver(self):
        """intel_pstate reads the top frequency only when it starts."""
        status = self.fs.read(PSTATE_STATUS)
        other = {"active": "passive", "passive": "active"}.get(status)
        if other:
            for name in (other, status):
                try:
                    self.fs.write(PSTATE_STATUS, name)
                except OSError as error:
                    if error.errno != errno.EBUSY:
                        raise
        self.cpu.rescan()
