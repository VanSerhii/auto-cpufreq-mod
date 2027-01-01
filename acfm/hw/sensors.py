"""Real readings only. What the machine does not report is None."""
import re
import time

from .battery import SUPPLY, Batteries, is_portable
from .cpu import CPU_DIR
from .ec_fan import EcFan
from .wiring import layout

CPU_CHIPS = ("coretemp", "k10temp", "zenpower", "k8temp", "fam15h_power", "via_cputemp")
# Preferred labels: the whole package, or the control temperature on AMD.
MAIN_TEMP_LABELS = ("package id", "tdie", "tctl")
POWERCAP = "/sys/class/powercap"
FAN_SECONDS = 6
# Each question stops the whole system for a moment, or may keep a disk awake.
SLOW_CHIPS = ("dell_smm", "drivetemp")
# Watts from which a power limit is no limit at all.
NO_LIMIT, NO_LIMIT_PORTABLE, NO_LIMIT_SHARE = 500, 170, 2.5


class Sensors:
    def __init__(self, fs, clock=time.monotonic, laptop_fan=None):
        self.laptop_fan = laptop_fan or EcFan(fs)
        self.fs = fs
        self.clock = clock
        self._ticks = {}
        self._energy = {}
        self.batteries = Batteries(fs, clock)
        self._find_temperature()
        self._find_power()
        self.find_fans()

    # ---- temperature ---------------------------------------------------

    def _find_temperature(self):
        self.temp_path, self.temp_critical, self.temp_source = None, None, ""
        best = None
        for chip in self.fs.glob("/sys/class/hwmon/hwmon*"):
            name = self.fs.read(f"{chip}/name", "")
            if name not in CPU_CHIPS:
                continue
            for path in self.fs.glob(f"{chip}/temp*_input"):
                label = self.fs.read(path.replace("_input", "_label"), "").lower()
                rank = next((i for i, wanted in enumerate(MAIN_TEMP_LABELS)
                             if label.startswith(wanted)), len(MAIN_TEMP_LABELS))
                if best is None or rank < best[0]:
                    best = (rank, path, name)
        if best is None:
            for zone in self.fs.glob("/sys/class/thermal/thermal_zone*"):
                kind = self.fs.read(f"{zone}/type", "")
                rank = {"x86_pkg_temp": 0, "acpitz": 1}.get(kind)
                if rank is not None and (best is None or rank < best[0]):
                    best = (rank, f"{zone}/temp", kind)
        if best:
            self.temp_path, self.temp_source = best[1], best[2]
            critical = self.fs.read_int(best[1].replace("_input", "_crit"))
            if best[1].endswith("_input") and critical and 60000 <= critical <= 125000:
                self.temp_critical = critical / 1000

    def temperature(self):
        if not self.temp_path:
            return None
        value = self.fs.read_int(self.temp_path)
        if value is None or not 0 < value < 150000:
            return None
        return value / 1000

    # ---- fan -----------------------------------------------------------

    def find_fans(self):
        """The fan of the processor, or else all that are not on a graphics card."""
        named, others = [], []
        for chip in self.fs.glob("/sys/class/hwmon/hwmon*"):
            if self.fs.read(f"{chip}/name", "") in ("amdgpu", "nouveau", "radeon", "xe", "i915"):
                continue
            known = layout(self.fs, chip)
            for path in self.fs.glob(f"{chip}/fan*_input"):
                stem = path.rsplit("/", 1)[1].removesuffix("_input")
                label = known.get(stem, ("",))[0] or self.fs.read(
                    path.replace("_input", "_label"), "").lower()
                (named if "cpu" in label or "processor" in label else others).append(path)
        self.fans = named or others
        self._speeds, self._fan_at, self._driver_turns = [], None, False
        self._ask_fans()

    @property
    def controller(self):
        """The controller of a laptop tells it. A driver beside it knows only zeros."""
        return self.laptop_fan.known

    @property
    def has_fan(self):
        return bool(self.fans) or self.controller

    def chips(self):
        """All sensor drivers, so that a report tells what Linux sees."""
        return sorted({self.fs.read(f"{chip}/name", "?")
                       for chip in self.fs.glob("/sys/class/hwmon/hwmon*")})

    def _ask_fans(self):
        """Rarely, because on some computers each question stops the whole system
        for a moment."""
        now = self.clock()
        if self._fan_at is not None and 0 <= now - self._fan_at < FAN_SECONDS:
            return
        self._fan_at = now
        if not self.controller:
            self._speeds = [s for s in map(self.fs.read_int, self.fans) if s is not None]
            self._driver_turns = self._driver_turns or any(self._speeds)
            if self._driver_turns:
                return
            self.laptop_fan.try_out()
        if self.controller:
            self._speeds = self.laptop_fan.read()

    def fan_speeds(self):
        """Of the controller each fan, of a driver only that of the processor."""
        self._ask_fans()
        return self._speeds

    @property
    def fan_in_percent(self):
        return self.laptop_fan.percent

    def fan(self):
        """Turns per minute; 0 is a fan at rest."""
        speeds = self.fan_speeds()
        return None if self.fan_in_percent else max(speeds, default=None)

    def fan_percent(self):
        """Percent of the full speed, where nothing better is known."""
        speeds = self.fan_speeds()
        return max(speeds, default=None) if self.fan_in_percent else None

    # ---- package power -------------------------------------------------

    def _find_power(self):
        """RAPL counters (Intel, and AMD Zen), else the AMD family 15h sensor."""
        self.rapl = []
        for path in self.fs.glob(f"{POWERCAP}/intel-rapl:*"):
            if self.fs.read(f"{path}/name", "").startswith("package"):
                self.rapl.append(path)
        self.power_paths = []
        for chip in self.fs.glob("/sys/class/hwmon/hwmon*"):
            if self.fs.read(f"{chip}/name", "") in ("fam15h_power", "zenpower"):
                self.power_paths += self.fs.glob(f"{chip}/power1_input")

    def package_power(self):
        """Average watts since the last call, or None."""
        now, total, valid = self.clock(), 0.0, False
        for path in self.rapl:
            energy = self.fs.read_int(f"{path}/energy_uj")
            if energy is None:
                continue
            previous = self._energy.get(path)
            self._energy[path] = (now, energy)
            if previous is None or now <= previous[0]:
                continue
            used = energy - previous[1]
            if used < 0:  # The counter wrapped around.
                used += self.fs.read_int(f"{path}/max_energy_range_uj", 0)
            if used >= 0:
                total += used / 1e6 / (now - previous[0])
                valid = True
        if self.rapl:
            return total if valid else None
        values = [self.fs.read_int(p) for p in self.power_paths]
        values = [v / 1e6 for v in values if v is not None]
        return sum(values) if values else None

    def typical_power(self):
        """Watts that the processor is made for (its TDP), if it tells them."""
        for path in self.rapl:
            for index in range(3):
                if self.fs.read(f"{path}/constraint_{index}_name") == "long_term":
                    value = self.fs.read_int(f"{path}/constraint_{index}_max_power_uw")
                    if value:
                        return value / 1e6
        return None

    def is_no_limit(self, watts):
        """Makers switch a limit off by setting it absurdly high: a real laptop
        says 200 W. Such a number must neither be shown nor raised."""
        typical = self.typical_power()
        if typical:
            return watts > NO_LIMIT_SHARE * typical
        return watts >= (NO_LIMIT_PORTABLE if self.portable else NO_LIMIT)

    @property
    def portable(self):
        return is_portable(self.fs)

    def power_limit(self):
        """The sustained package limit (PL1) that is in force. Laptops often keep
        a second one beside the register (intel-rapl-mmio): the lowest wins."""
        found = []
        for path in self.fs.glob(f"{POWERCAP}/intel-rapl*:*"):
            if not self.fs.read(f"{path}/name", "").startswith("package"):
                continue
            for index in range(3):
                if self.fs.read(f"{path}/constraint_{index}_name") == "long_term":
                    value = self.fs.read_int(f"{path}/constraint_{index}_power_limit_uw")
                    if value and not self.is_no_limit(value / 1e6):
                        found.append(value / 1e6)
        return min(found, default=None)

    def power_scale(self):
        """Watts at which a picture of the present power is full."""
        return (self.power_limit() or self.typical_power()
                or (28 if self.portable else 65))

    # ---- load and frequency --------------------------------------------

    def load(self):
        """(total percent, {cpu: percent}) since the last call."""
        total, cores = None, {}
        for line in (self.fs.read("/proc/stat", "") or "").splitlines():
            match = re.match(r"cpu(\d*)\s+(.+)", line)
            if not match:
                continue
            name = match[1]
            fields = [int(x) for x in match[2].split()[:8]]
            idle, whole = sum(fields[3:5]), sum(fields)
            old_idle, old_whole = self._ticks.get(name, (0, 0))
            self._ticks[name] = (idle, whole)
            passed = whole - old_whole
            if old_whole == 0 or passed <= 0:
                percent = None
            else:
                percent = max(0.0, min(100.0, 100 * (1 - (idle - old_idle) / passed)))
            if name == "":
                total = percent
            else:
                cores[int(name)] = percent
        return total, cores

    def frequencies(self, cpus):
        """{cpu: kHz}, only for CPUs that report it."""
        result = {}
        for cpu in cpus:
            value = self.fs.read_int(f"{CPU_DIR}/cpu{cpu}/cpufreq/scaling_cur_freq")
            if value:
                result[cpu] = value
        return result

    # ---- battery and mains ---------------------------------------------

    def supply(self):
        """Mains state and system batteries. Mouse batteries are skipped."""
        mains, batteries = [], []
        for path in self.fs.glob(f"{SUPPLY}/*"):
            kind = self.fs.read(f"{path}/type", "")
            if self.fs.read(f"{path}/scope", "System") == "Device":
                continue
            if kind in ("Mains", "USB"):
                online = self.fs.read_int(f"{path}/online")
                if online is not None:
                    mains.append(online > 0)
            elif kind == "Battery" and self.fs.read(f"{path}/present", "1") == "1":
                batteries.append(self.batteries.read(path))
        if mains:
            on_ac = any(mains)
        else:
            on_ac = not any(b["status"] == "Discharging" for b in batteries)
        return on_ac, batteries

    def running_programs(self):
        """Names of running programs, as the kernel shortens them (15 chars)."""
        return {
            name.lower() for name in
            (self.fs.read(p) for p in self.fs.glob("/proc/[0-9]*/comm")) if name
        }
