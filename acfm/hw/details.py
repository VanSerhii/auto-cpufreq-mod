"""Everything else that the sensors of the computer tell, read only on request.

The window asks for this while its page is open. The answer is kept for a
second, because any user may ask and fast energy readings can leak secrets.
"""
import re

from .board import computer, real
from .cpu import CPU_DIR
from .disks import chips, disks
from .identity import identify
from .sensors import FAN_SECONDS, POWERCAP, SLOW_CHIPS
from .wiring import explain, layout

KEEP = 1.0
SHOWN_FLAGS = (("sse4_2", "SSE4.2"), ("avx", "AVX"), ("avx2", "AVX2"), ("fma", "FMA"),
               ("avx512f", "AVX-512"), ("avx_vnni", "AVX-VNNI"), ("amx_tile", "AMX"),
               ("aes", "AES"), ("sha_ni", "SHA"), ("vmx", "VT-x"), ("svm", "AMD-V"))
UNITS = {"temp": 1e3, "in": 1e3, "curr": 1e3, "power": 1e6, "fan": 1}
IDLE_CPUS = 16  # Enough for an average.


class Details:
    def __init__(self, fs, cpu, msr, clock, is_no_limit=None, sensors=None):
        self.sensors = sensors
        self.is_no_limit = is_no_limit or (lambda _watts: False)
        self.fs, self.cpu, self.msr, self.clock = fs, cpu, msr, clock
        self._energy, self._idle, self._answer = {}, None, (None, {})
        self._slow, self._disk_chips = {}, {}
        self._cores = self._topology()
        self._graphics = self._find_graphics()

    # ---- what never changes -------------------------------------------------

    def _topology(self):
        """[[cpu, ...], ...]: the threads of each core, in natural order."""
        found = {}
        for cpu in self.cpu.online:
            read = lambda name, default: self.fs.read(
                f"{CPU_DIR}/cpu{cpu}/topology/{name}", default)
            key = (read("physical_package_id", "0"), read("die_id", "0"),
                   read("core_id", str(cpu)))
            found.setdefault(key, []).append(cpu)
        return list(found.values())

    def _caches(self):
        """{"L1d": (count, KiB in all), ...}"""
        seen, total = set(), {}
        for cpu in self.cpu.online:
            for path in self.fs.glob(f"{CPU_DIR}/cpu{cpu}/cache/index*"):
                level = self.fs.read(f"{path}/level", "")
                kind = self.fs.read(f"{path}/type", "")
                size = re.fullmatch(r"(\d+)([KM])", self.fs.read(f"{path}/size", ""))
                name = f"L{level}" + {"Data": "d", "Instruction": "i"}.get(kind, "")
                key = (name, self.fs.read(f"{path}/shared_cpu_list", str(cpu)))
                if not size or key in seen:
                    continue
                seen.add(key)
                count, sum_ = total.get(name, (0, 0))
                total[name] = (count + 1,
                               sum_ + int(size[1]) * (1024 if size[2] == "M" else 1))
        return total

    def _find_graphics(self):
        """(name, path of the present MHz, path of the highest) of built-in graphics."""
        for card in self.fs.glob("/sys/class/drm/card[0-9]"):
            vendor = self.fs.read(f"{card}/device/vendor", "")
            if vendor == "0x8086" and self.fs.exists(f"{card}/gt_act_freq_mhz"):
                return "Intel", f"{card}/gt_act_freq_mhz", f"{card}/gt_max_freq_mhz"
            freq = f"{card}/device/tile0/gt0/freq0"
            if vendor == "0x8086" and self.fs.exists(f"{freq}/act_freq"):
                return "Intel", f"{freq}/act_freq", f"{freq}/max_freq"
        return None

    def describe(self):
        info = {}
        for line in (self.fs.read("/proc/cpuinfo", "") or "").splitlines():
            key, _, value = line.partition(":")
            if not key.strip():
                break
            info[key.strip()] = value.strip()
        stepping = int(info["stepping"]) if info.get("stepping", "").isdigit() else 0
        flags = set(info.get("flags", "").split())
        holes = [path.rsplit("/", 1)[1] for path in self.fs.glob(
            f"{CPU_DIR}/vulnerabilities/*")
            if self.fs.read(path, "").startswith("Vulnerable")]
        checked = len(self.fs.glob(f"{CPU_DIR}/vulnerabilities/*"))
        found = identify(self.cpu.vendor, self.cpu.family, self.cpu.model_number, stepping,
                         self.cpu.model)
        packages = {self.fs.read(f"{CPU_DIR}/cpu{c}/topology/physical_package_id", "0")
                    for c in self.cpu.online}
        return {
            **found, "stepping": stepping, "model_number": self.cpu.model_number,
            "microcode": info.get("microcode", ""),
            "features": [name for flag, name in SHOWN_FLAGS if flag in flags],
            "caches": self._caches(), "core_cpus": self._cores, "packages": len(packages),
            "graphics": self._graphics[0] if self._graphics else (
                "Radeon" if "radeon" in info.get("model name", "").lower() else ""),
            "holes": holes, "holes_checked": checked,
            "computer": computer(self.fs.read),
            "board": real(self.fs.read("/sys/class/dmi/id/board_name", "")),
            "bios": self.fs.read("/sys/class/dmi/id/bios_version", ""),
        }

    # ---- what changes ---------------------------------------------------------

    def read(self):
        now = self.clock()
        if self._answer[0] is None or not 0 <= now - self._answer[0] < KEEP:
            self._answer = (now, {
                "volts": self._volts(), "domains": self._domains(now),
                "core_temperatures": self._core_temperatures(),
                "throttled": self._throttled(), "idle": self._idle_share(),
                "graphics_mhz": self._graphics and self.fs.read_int(self._graphics[1]),
                "graphics_max": self._graphics and self.fs.read_int(self._graphics[2]),
                "uncore_khz": next(filter(None, (
                    self.fs.read_int(f"{p}/current_freq_khz") for p in self.fs.glob(
                        f"{CPU_DIR}/intel_uncore_frequency/package_*"))), None),
                "limits": self._limits(), **self._all_sensors()})
        return self._answer[1]

    def _volts(self):
        """{first cpu of a core: volts} that the core asks for."""
        family, model = self.cpu.family, self.cpu.model_number
        zen = self.cpu.vendor in ("AMD", "Hygon") and (
            family in ("23", "24") or family == "25" and (
                model < 0x10 or 0x20 <= model < 0x60))  # Newer ones count otherwise.
        intel = self.cpu.vendor == "Intel" and family == "6" and model >= 0x2A
        found = {}
        for cpus in self._cores if zen or intel else ():
            value = self.msr.read(cpus[0], 0x198 if intel else 0xC0010293)
            if value is None:
                break
            volts = (value >> 32 & 0xFFFF) / 8192 if intel else (
                1.55 - 0.00625 * (value >> 14 & 0xFF))
            if 0.2 < volts < 1.8:
                found[str(cpus[0])] = round(volts, 3)
        return found

    def _domains(self, now):
        """Watts of the parts: core, uncore (graphics), dram, psys (computer)."""
        found = {}
        for path in self.fs.glob(f"{POWERCAP}/intel-rapl:*"):
            name = self.fs.read(f"{path}/name", "")
            energy = self.fs.read_int(f"{path}/energy_uj")
            if name.startswith("package") or energy is None:
                continue
            before, self._energy[path] = self._energy.get(path), (now, energy)
            if before and 0 < now - before[0] < 60 and energy >= before[1]:
                watts = (energy - before[1]) / 1e6 / (now - before[0])
                found[name] = found.get(name, 0) + watts
        return found

    def _core_temperatures(self):
        found = {}
        for chip in self.fs.glob("/sys/class/hwmon/hwmon*"):
            if self.fs.read(f"{chip}/name", "") not in ("coretemp", "k10temp", "zenpower"):
                continue
            for path in self.fs.glob(f"{chip}/temp*_label"):
                label = self.fs.read(path, "")
                value = self.fs.read_int(path.replace("_label", "_input"))
                if value is not None and re.fullmatch(r"Core \d+|Tccd\d+", label):
                    found[label] = value / 1000
        return found

    def _throttled(self):
        """How often heat has slowed it down since the start of the computer."""
        counts = [self.fs.read_int(f"{CPU_DIR}/cpu{cpu}/thermal_throttle/"
                                   "package_throttle_count") for cpu in self.cpu.online]
        return max((c for c in counts if c is not None), default=None)

    def _idle_share(self):
        """[(state, percent of the time)] since the last question."""
        now, times, count = self.clock(), {}, 0
        for cpu in self.cpu.online[:IDLE_CPUS]:
            states = self.fs.glob(f"{CPU_DIR}/cpu{cpu}/cpuidle/state*")
            count += bool(states)
            for path in states:
                name = self.fs.read(f"{path}/name", "")
                times[name] = times.get(name, 0) + self.fs.read_int(f"{path}/time", 0)
        before, self._idle = self._idle, (now, times)
        if not before or not count or not 0 < now - before[0] < 60:
            return []
        whole = (now - before[0]) * 1e6 * count
        return [(name, max(0, min(100, 100 * (value - before[1].get(name, value)) / whole)))
                for name, value in times.items()]

    def _limits(self):
        found = {}
        for path in self.fs.glob(f"{POWERCAP}/intel-rapl*:*"):
            if not self.fs.read(f"{path}/name", "").startswith("package"):
                continue
            for index in range(3):
                name = self.fs.read(f"{path}/constraint_{index}_name", "")
                value = self.fs.read_int(f"{path}/constraint_{index}_power_limit_uw")
                if name and value and not self.is_no_limit(value / 1e6):
                    found[name] = min(found.get(name, 1e9), value / 1e6)
        return found

    def _all_sensors(self):
        found = disks(self.fs)
        self._disk_chips = chips(self.fs, found)
        return {"disks": found, "sensors": self._sensors()}

    def _sensors(self):
        """Every sensor of every driver, just as Linux names them."""
        found, main = [], self.sensors.fans if self.sensors else []
        controller = bool(self.sensors) and self.sensors.controller
        for number, speed in enumerate(self.sensors.fan_speeds() if controller else ()):
            found.append({"chip": "controller",
                          "kind": "fan_percent" if self.sensors.fan_in_percent else "fan",
                          "value": speed, "meaning": "" if number else "cpu_fan",
                          "main": not number, "label": "", "disk": "", "critical": None})
        for chip in self.fs.glob("/sys/class/hwmon/hwmon*"):
            name = self.fs.read(f"{chip}/name", "?")
            if name not in SLOW_CHIPS:
                found += self._chip(chip, name, main, controller)
                continue
            now = self.clock()
            then, kept = self._slow.get(chip, (None, []))
            if then is None or not 0 <= now - then < FAN_SECONDS:
                kept = self._chip(chip, name, main, controller)
                self._slow[chip] = now, kept
            found += kept
        return found

    def _chip(self, chip, name, main, controller):
        found, known = [], layout(self.fs, chip)
        for path in self.fs.glob(f"{chip}/*_input") + self.fs.glob(
                f"{chip}/power*_average"):
            stem = path.rsplit("/", 1)[1].rpartition("_")[0]
            kind = re.match(r"[a-z]+", stem)[0]
            value = self.fs.read_int(path)
            if kind not in UNITS or value is None or kind == "fan" and controller:
                continue
            value /= UNITS[kind]
            if kind == "temp" and not -30 < value < 150:
                continue  # A sensor that is not connected.
            label = self.fs.read(f"{chip}/{stem}_label", "")
            meaning = ""
            if kind != "in" or not label:  # The driver has scaled that one.
                meaning, value = explain(known, stem, value)
            critical = self.fs.read_int(f"{chip}/{stem}_crit")
            found.append({
                "chip": name, "kind": kind, "value": value, "meaning": meaning,
                "main": [path] == main,
                "label": label, "disk": self._disk_chips.get(chip.rsplit("/", 1)[1], ""),
                "highest": self.fs.read_int(f"{chip}/{stem}_max") if kind == "fan" else None,
                "critical": critical / 1000 if kind == "temp" and critical else None})
        return found
