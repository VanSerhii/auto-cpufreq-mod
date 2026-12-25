"""Made-up machines: a /sys and /proc tree for each kind of CPU and driver.

KernelSysfs also refuses the writes that a real kernel refuses.
"""
import errno
from pathlib import Path

from acfm.hw.msr import Msr
from acfm.hw.sysfs import Sysfs

CPU = "sys/devices/system/cpu"
EPP_ALL = "default performance balance_performance balance_power power"
BUSY = 1 << 63
GENERIC = "conservative ondemand userspace powersave performance schedutil"


class KernelSysfs(Sysfs):
    def write(self, path, value):
        value, folder, name = str(value), path.rsplit("/", 1)[0], path.rsplit("/", 1)[1]
        if not self.exists(path):
            raise OSError(errno.ENOENT, "No such file")
        if name == "scaling_governor":
            if value not in self.read(f"{folder}/scaling_available_governors").split():
                raise OSError(errno.EINVAL, "Invalid argument")
        if name == "energy_performance_preference":
            allowed = self.read(f"{folder}/energy_performance_available_preferences")
            if value not in allowed.split():
                raise OSError(errno.EINVAL, "Invalid argument")
            if self.read(f"{folder}/scaling_governor") == "performance":
                raise OSError(errno.EBUSY, "Device or resource busy")
        if name == "scaling_max_freq" and int(value) < self.read_int(f"{folder}/scaling_min_freq"):
            raise OSError(errno.EINVAL, "Invalid argument")
        if name == "scaling_min_freq" and int(value) > self.read_int(f"{folder}/scaling_max_freq"):
            raise OSError(errno.EINVAL, "Invalid argument")
        if name.endswith("power_limit_uw") and self.exists(f"{folder}/locked"):
            raise OSError(errno.EACCES, "Permission denied")
        if name == "platform_profile" and value not in self.read(f"{path}_choices").split():
            raise OSError(errno.EINVAL, "Invalid argument")
        if name == "charge_types":
            kinds = self.read(path).replace("[", "").replace("]", "").split()
            if value not in kinds:
                raise OSError(errno.EINVAL, "Invalid argument")
            value = " ".join(f"[{k}]" if k == value else k for k in kinds)
        if name == "charge_control_start_threshold" and int(value) >= self.read_int(
                f"{folder}/charge_control_end_threshold"):
            raise OSError(errno.EINVAL, "Invalid argument")
        if name == "charge_control_end_threshold" and int(value) <= self.read_int(
                f"{folder}/charge_control_start_threshold", -1):
            raise OSError(errno.EINVAL, "Invalid argument")
        super().write(path, value)


def nuvoton(root, vendor, board, chip="nct6798", volts=(), fans=()):
    """A Nuvoton chip on any board; volts are what the pins of the chip see."""
    path = "sys/class/hwmon/hwmon20"
    put(root, "sys/class/dmi/id/board_vendor", vendor)
    put(root, "sys/class/dmi/id/board_name", board)
    put(root, f"{path}/name", chip)
    for index, value in enumerate(volts):
        put(root, f"{path}/in{index}_input", value)
    for index, value in enumerate(fans, 1):
        put(root, f"{path}/fan{index}_input", value)


def board_chip(root, name="H77M-D3H"):
    """What it87 adds on a real Gigabyte H77M-D3H."""
    chip = "sys/class/hwmon/hwmon20"
    put(root, "sys/class/dmi/id/board_vendor", "Gigabyte Technology Co., Ltd.")
    put(root, "sys/class/dmi/id/board_name", name)
    put(root, f"{chip}/name", "it8728")
    for index, turns in enumerate((981, 0, 1285, 0, 0), 1):
        put(root, f"{chip}/fan{index}_input", turns)
    for index, volts in enumerate((1070, 1970, 2030, 2000, 2220, 890, 1520, 3380, 3070)):
        put(root, f"{chip}/in{index}_input", volts)
    put(root, f"{chip}/in7_label", "3VSB")
    put(root, f"{chip}/in8_label", "Vbat")
    for index, degrees in enumerate((25000, 24000), 1):
        put(root, f"{chip}/temp{index}_input", degrees)


class FakeMsr(Msr):
    """Registers from a file, and the voltage mailbox as firmware answers it.
    What it does is read from the file "mailbox": "open", "ignores" or "refuses"."""

    def __init__(self, fs):
        super().__init__(fs)
        self.answer, self.offsets = BUSY, {}

    def read(self, cpu, register):
        return self.answer if register == 0x150 else super().read(cpu, register)

    def write(self, cpu, register, value):
        if register != 0x150:
            return super().write(cpu, register, value)
        kind = self.fs.read("mailbox")
        if kind is None:
            raise OSError(errno.EIO, "Input/output error")
        plane, command, data = value >> 40 & 0xFF, value >> 32 & 0xFF, value & 0xFFFFFFFF
        assert value & BUSY and plane in (0, 2) and command in (0x10, 0x11)
        if command == 0x11:
            assert data == 0 or data >> 31 & 1, "the voltage must never rise"
            if kind == "open":
                self.offsets[cpu, plane] = data
        self.answer = 0x7 << 32 if kind == "refuses" else self.offsets.get((cpu, plane), 0)


def put(root, path, value):
    target = Path(root) / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"{value}\n", encoding="utf-8")


def build(root, *, vendor="GenuineIntel", model="Test CPU", family=6, threads=4,
          smt=2, driver="intel_pstate", governors="performance powersave", epp=EPP_ALL,
          low=400000, high=4000000, base=0, turbo="no_turbo", epb=False,
          chip="coretemp", temp=45000, crit=100000, rapl=True, battery=None, battery_facts=(), charge="",
          platform="", fan=None, quick=False,
          ac=1, limits=(28, 35), locked=False, ratios=None, number=94, made_for=0, mmio=0, stepping=9, flags="sse4_2 avx avx2 aes vmx", volts=None, domains=None,
          l3=0, extra=False,
          mailbox=None, held=None, listed="", efficiency=0, efficiency_high=3000000):
    root = Path(root)
    put(root, "proc/cpuinfo", "\n".join(
        f"processor\t: {i}\nvendor_id\t: {vendor}\ncpu family\t: {family}\n"
        f"model\t\t: {number}\nmodel name\t: {model}\nstepping\t: {stepping}\n"
        f"microcode\t: 0xc6\nflags\t\t: {flags}\n" for i in range(threads)))
    put(root, "proc/stat", "cpu 100 0 100 1000 0 0 0 0\n" + "\n".join(
        f"cpu{i} 25 0 25 250 0 0 0 0" for i in range(threads)))
    put(root, f"{CPU}/online", f"0-{threads - 1}")
    first_small = threads - efficiency
    if efficiency:
        put(root, "sys/devices/cpu_core/cpus", f"0-{first_small - 1}")
        put(root, "sys/devices/cpu_atom/cpus", f"{first_small}-{threads - 1}")
    for i in range(threads):
        small = i >= first_small
        put(root, f"{CPU}/cpu{i}/topology/core_id", 100 + i if small else i // smt)
        put(root, f"{CPU}/cpu{i}/topology/physical_package_id", 0)
        if epb:
            put(root, f"{CPU}/cpu{i}/power/energy_perf_bias", 6)
        if not driver:
            continue
        folder = f"{CPU}/cpufreq/policy{i}"
        top = efficiency_high if small else high
        values = {
            "related_cpus": i, "affected_cpus": i, "scaling_driver": driver,
            "scaling_available_governors": governors,
            "scaling_governor": "schedutil" if "schedutil" in governors else "powersave",
            "cpuinfo_min_freq": low, "cpuinfo_max_freq": top,
            "scaling_min_freq": low, "scaling_max_freq": top,
        }
        if epp:
            values["energy_performance_available_preferences"] = epp
            values["energy_performance_preference"] = "balance_performance"
        if listed:
            values["scaling_available_frequencies"] = listed
        if base:
            values["base_frequency"] = base
        if turbo == "policy":
            values["boost"] = 1
        for name, value in values.items():
            put(root, f"{folder}/{name}", value)
        put(root, f"{CPU}/cpu{i}/cpufreq/scaling_cur_freq", 1200000 + i * 100000)
    if turbo == "no_turbo":
        put(root, f"{CPU}/intel_pstate/no_turbo", 0)
    elif turbo == "boost":
        put(root, f"{CPU}/cpufreq/boost", 1)
    # An unrelated sensor comes first on purpose: it must not be taken for the CPU.
    put(root, "sys/class/hwmon/hwmon0/name", "nvme")
    put(root, "sys/class/hwmon/hwmon0/temp1_input", 71000)
    if quick:
        put(root, f"{CPU}/intel_pstate/hwp_dynamic_boost", 0)
    if platform:
        put(root, "sys/firmware/acpi/platform_profile_choices", platform)
        put(root, "sys/firmware/acpi/platform_profile", "balanced")
    if fan is not None:
        put(root, "sys/class/hwmon/hwmon0/fan1_input", 4999)
        put(root, "sys/class/hwmon/hwmon3/name", "amdgpu")
        put(root, "sys/class/hwmon/hwmon3/fan1_input", 8000)
        put(root, "sys/class/hwmon/hwmon4/name", "dell_smm")
        put(root, "sys/class/hwmon/hwmon4/fan1_label", "Processor Fan")
        put(root, "sys/class/hwmon/hwmon4/fan1_input", fan)
    if chip:
        put(root, "sys/class/hwmon/hwmon1/name", chip)
        put(root, "sys/class/hwmon/hwmon1/temp1_input", temp)
        label = "Package id 0" if chip == "coretemp" else "Tctl"
        put(root, "sys/class/hwmon/hwmon1/temp1_label", label)
        if crit:
            put(root, "sys/class/hwmon/hwmon1/temp1_crit", crit)
    if rapl:
        zone = "sys/class/powercap/intel-rapl:0"
        put(root, f"{zone}/name", "package-0")
        put(root, f"{zone}/energy_uj", 1000000)
        put(root, f"{zone}/max_energy_range_uj", 262143328850)
        put(root, f"{zone}/constraint_0_name", "long_term")
        put(root, f"{zone}/constraint_0_power_limit_uw", limits[0] * 1000000)
        put(root, f"{zone}/constraint_1_name", "short_term")
        put(root, f"{zone}/constraint_1_power_limit_uw", limits[1] * 1000000)
        put(root, f"{zone}/constraint_0_max_power_uw", made_for * 1000000)
        if mmio:
            second = "sys/class/powercap/intel-rapl-mmio:0"
            put(root, f"{second}/name", "package-0")
            put(root, f"{second}/constraint_0_name", "long_term")
            put(root, f"{second}/constraint_0_power_limit_uw", mmio * 1000000)
        if locked:
            put(root, f"{zone}/locked", 1)
    for name, joules in (domains or {}).items():
        index = list(domains).index(name)
        zone = f"sys/class/powercap/intel-rapl:0:{index}"
        put(root, f"{zone}/name", name)
        put(root, f"{zone}/energy_uj", joules * 1000000)
    if l3:
        for i in range(threads):
            core = [c for c in range(threads) if c // smt == i // smt and i < first_small] or [i]
            for index, (level, kind, size, shared) in enumerate((
                    (1, "Data", "48K", core), (1, "Instruction", "32K", core),
                    (2, "Unified", "512K", core), (3, "Unified", f"{l3}K", range(threads)))):
                cache = f"{CPU}/cpu{i}/cache/index{index}"
                put(root, f"{cache}/level", level)
                put(root, f"{cache}/type", kind)
                put(root, f"{cache}/size", size)
                put(root, f"{cache}/shared_cpu_list", ",".join(map(str, shared)))
    if volts:
        for i in range(0, threads, smt):
            put(root, f"dev/cpu/{i}/msr", "")
            with open(root / f"dev/cpu/{i}/msr", "wb") as file:
                file.seek(0x198 if vendor == "GenuineIntel" else 0xC0010293)
                word = int(volts * 8192) << 32 if vendor == "GenuineIntel" else (
                    round((1.55 - volts) / 0.00625) << 14)
                file.write(word.to_bytes(8, "little"))
    if extra:
        for index, (name, files) in enumerate({
                "nvme": {"temp1_input": 38850, "temp1_label": "Composite", "temp1_crit": 84850},
                "iwlwifi_1": {"temp1_input": 41000}, "acpitz": {"temp1_input": 44000},
                "pch_icelake": {"temp1_input": 42000},
                "BAT1": {"in0_input": 12270, "curr1_input": 800}}.items(), 10):
            put(root, f"sys/class/hwmon/hwmon{index}/name", name)
            for file, value in files.items():
                put(root, f"sys/class/hwmon/hwmon{index}/{file}", value)
        for i in range(threads // smt):
            put(root, f"sys/class/hwmon/hwmon1/temp{i + 2}_label", f"Core {i}")
            put(root, f"sys/class/hwmon/hwmon1/temp{i + 2}_input", temp - 2000 + 1000 * i)
        for i in range(threads):
            put(root, f"{CPU}/cpu{i}/thermal_throttle/package_throttle_count", 3)
            for state, (name, micros) in enumerate((("POLL", 0), ("C1", 0), ("C6", 0),
                                                    ("C10", 0))):
                put(root, f"{CPU}/cpu{i}/cpuidle/state{state}/name", name)
                put(root, f"{CPU}/cpu{i}/cpuidle/state{state}/time", micros)
        put(root, "sys/class/drm/card0/device/vendor", "0x8086")
        put(root, "sys/class/drm/card0/gt_act_freq_mhz", 300)
        put(root, "sys/class/drm/card0/gt_max_freq_mhz", 900)
        put(root, "sys/class/dmi/id/sys_vendor", "HP")
        put(root, "sys/class/dmi/id/product_name", "HP Laptop 15-dw2xxx")
        put(root, "sys/class/dmi/id/bios_version", "F.71")
        put(root, f"{CPU}/vulnerabilities/spectre_v2", "Mitigation: Enhanced IBRS")
    if ratios:
        # Registers at their own offsets, as in the real /dev/cpu/0/msr.
        put(root, "dev/cpu/0/msr", "")
        with open(root / "dev/cpu/0/msr", "wb") as file:
            for register, value in ((0xCE, 1 << 28),  # Set on locked models too.
                                    (0x1AD, 0x2A2A2A2B if ratios != "locked" else 0x1E1E2021)):
                file.seek(register)
                file.write(value.to_bytes(8, "little"))
            if held is not None:
                file.seek(0x64F)
                file.write(held.to_bytes(8, "little"))
        put(root, f"{CPU}/intel_pstate/status", "active")
    if mailbox:
        put(root, "mailbox", mailbox)
    if battery:
        put(root, "sys/class/power_supply/AC/type", "Mains")
        put(root, "sys/class/power_supply/AC/online", ac)
        for name, value in {
            "type": "Battery", "present": 1, "status": battery, "capacity": 64,
            "power_now": 11400000, "voltage_now": 11550000, "energy_full": 47000000,
            "energy_full_design": 53000000, "cycle_count": 212, "model_name": "TEST",
            **dict(battery_facts),
        }.items():
            if value is None:
                continue
            put(root, f"sys/class/power_supply/BAT0/{name}", value)
        supply = "sys/class/power_supply/BAT0"
        if "percent" in charge:
            put(root, f"{supply}/charge_control_end_threshold", 100)
            put(root, f"{supply}/charge_control_start_threshold", 0)
        if "dell" in charge:
            put(root, f"{supply}/charge_types", "[Standard] Fast Custom")
        if charge == "types":
            put(root, f"{supply}/charge_types", "[Fast] Long_Life")
        if charge == "ideapad":
            put(root, "sys/bus/platform/drivers/ideapad_acpi/VPC2004:00/conservation_mode", 0)
        put(root, "sys/class/power_supply/hid-mouse/type", "Battery")
        put(root, "sys/class/power_supply/hid-mouse/scope", "Device")
        put(root, "sys/class/power_supply/hid-mouse/status", "Discharging")
    return KernelSysfs(root)


AMD = {"vendor": "AuthenticAMD", "chip": "k10temp", "crit": None, "family": 25}
MACHINES = {
    "intel-hwp-laptop": dict(model="11th Gen Intel Core i7-1165G7", threads=8, high=4700000,
                             base=2800000, battery="Discharging", ac=0),
    # As reported by a real OptiPlex 3050.
    "intel-desktop": dict(model="Intel(R) Core(TM) i5-7500T CPU @ 2.70GHz", threads=4, smt=1,
                          high=3300000, low=800000, base=2700000, crit=80000, limits=(35, 44), ratios="locked",
                          platform="cool quiet balanced performance", fan=1450, quick=True,
                          number=158, mailbox="open", held=1 << 12),
    "intel-unlocked": dict(model="Intel(R) Core(TM) i7-8700K CPU @ 3.70GHz", threads=12,
                           high=4300000, low=800000, base=3700000, limits=(95, 119),
                           ratios="open", number=158, mailbox="open", held=0),
    "intel-hybrid": dict(model="12th Gen Intel Core i7-12700H", threads=20, efficiency=8,
                         high=4700000, efficiency_high=3500000, base=2300000),
    "intel-active-no-hwp": dict(model="Intel Core i5-4300U", epp="", epb=True, high=2900000,
                                low=800000),
    "intel-passive": dict(model="Intel Core i5-3320M", driver="intel_cpufreq",
                          governors=GENERIC, epp="", epb=True, high=3300000, low=1200000),
    "intel-core2": dict(model="Intel Core 2 Duo T9400", driver="acpi-cpufreq", threads=2, smt=1,
                        governors=GENERIC, epp="", turbo=None, high=2534000,
                        listed="2534000 2533000 1600000 800000", low=800000,
                        rapl=False),
    "amd-zen4-epp": dict(AMD, platform="low-power balanced performance", fan=0, model="AMD Ryzen 7 7840U", driver="amd-pstate-epp", threads=16,
                         high=5132000, turbo="boost"),
    "amd-zen3-passive": dict(AMD, model="AMD Ryzen 7 5800X", driver="amd-pstate",
                             governors=GENERIC, epp="", high=4850000, turbo="boost"),
    "amd-policy-boost": dict(AMD, model="AMD Ryzen AI 9 HX 370", driver="amd-pstate-epp",
                             threads=8, high=5157000, turbo="policy"),
    "amd-zen1-acpi": dict(AMD, model="AMD Ryzen 5 1600", family=23, driver="acpi-cpufreq",
                          governors=GENERIC, epp="", high=3200000, low=1550000,
                          turbo="boost"),
    "amd-llano": dict(AMD, model="AMD A6-3420M APU", family=18, driver="acpi-cpufreq",
                      governors="conservative ondemand powersave performance", epp="",
                      high=1500000, low=800000, turbo="boost", rapl=False),
    "virtual-machine": dict(model="QEMU Virtual CPU", driver="", turbo=None, chip=None,
                            rapl=False, smt=1),
}


APPS = "sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service"
UNITS = {  # What a laptop runs, with a weight for the made-up work.
    "app.slice/app-gnome-google\\x2dchrome-4242.scope": 46,
    "app.slice/app-org.gnome.Nautilus.slice": 6, "app.slice/app-gnome-code-31.scope": 21,
    "app.slice/app-gnome-org.telegram.desktop-77.scope": 9,
    "session.slice/org.gnome.Shell@wayland.service": 14,
    "app.slice/app-org.gnome.Ptyxis.slice": 3}


def programs(root, seconds):
    """Processor time of made-up programs after so many seconds of work."""
    for unit, weight in UNITS.items():
        put(root, f"{APPS}/{unit}/cpu.stat", f"usage_usec {int(weight * 26000 * seconds)}")
    put(root, "sys/fs/cgroup/system.slice/auto-cpufreq-mod.service/cpu.stat",
        f"usage_usec {int(3000 * seconds)}")


def past(root, days=30, now=None, balanced=True):
    """The history of an invented laptop."""
    import math
    import time
    from acfm.core.journal import Journal
    now = now or time.time()
    clock = [now]
    journal = Journal(Path(root) / "history.db", lambda: clock[0])
    rows, runs, level = [], {}, 80.0
    for index in range(days * 288):
        start = int((now - days * 86400) // 300 + index + 1) * 300
        local = time.localtime(start)
        hour = local.tm_hour + local.tm_min / 60
        if start >= now - 300 or hour < 7 or hour > 23.2 or 13 < hour < 14.2:
            continue
        plugged = 7 <= hour < 9.4 or 17 < hour < 19
        level = min(100, level + 2.4) if plugged else max(12, level - 0.72)
        work = 0.5 + 0.5 * math.sin(index / 7) * math.sin(index / 31)
        mode = "balanced" if plugged or (balanced and local.tm_wday in (1, 3)) else "power-saver"
        power = 3 + 11 * work * (1 if mode == "balanced" else 0.7)
        draw = None if plugged else power + 4.4
        rows.append((start, 300, 0 if plugged else 300, 42 + 26 * work, 48 + 36 * work, power,
                     8 + 50 * work, level, draw, mode))
        if draw:
            run = runs.setdefault((start // 86400, mode, 1 + int(work * 2.9)), [0, 0])
            run[0] += 300
            run[1] += draw / 12
    journal._write(*(("insert or replace into rows values (?,?,?,?,?,?,?,?,?,?)", row)
                     for row in rows),
                   *(("insert or replace into runs values (?,?,?,?,?)", (*key, *run))
                     for key, run in runs.items()),
                   *(("insert or replace into wear values (?,?,?,?,?)", (
                       int(now // 86400) - 30 * back, "BAT0 TEST", 47 - 0.0 + 0.42 * back, 53,
                       212 - 9 * back)) for back in range(9)))
    journal.close()
