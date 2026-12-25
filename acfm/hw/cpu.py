"""CPU detection and frequency control through the Linux cpufreq interface.

The code asks the kernel what this machine can do and never looks up a model
in a list, so a processor newer than this program works as well. The scaling
driver decides how a profile is expressed:

  active      intel_pstate and amd-pstate-epp. Only two governors exist,
              "powersave" and "performance". Here "powersave" is the normal
              dynamic mode, and EPP (or EPB) sets the balance.
  governed    intel_cpufreq, amd-pstate (passive and guided), acpi-cpufreq
              and the older drivers. Generic governors are used. Here
              "powersave" would pin the CPU to its lowest frequency, so it is
              never chosen.
  none        No cpufreq driver, for example in a virtual machine.
"""
import re
from dataclasses import dataclass, field

from .sysfs import Sysfs, parse_cpu_list

CPU_DIR = "/sys/devices/system/cpu"
NO_TURBO = f"{CPU_DIR}/intel_pstate/no_turbo"
HWP_BOOST = f"{CPU_DIR}/intel_pstate/hwp_dynamic_boost"
BOOST = f"{CPU_DIR}/cpufreq/boost"

VENDORS = {"GenuineIntel": "Intel", "AuthenticAMD": "AMD", "HygonGenuine": "Hygon"}

# Best first. The first one that the driver offers is used.
DYNAMIC_GOVERNORS = ("schedutil", "ondemand", "conservative")

# Profile -> wanted EPP values, best first.
EPP = {
    "power-saver": ("power", "balance_power"),
    "balanced-battery": ("balance_power", "balance_performance", "default"),
    "balanced": ("balance_performance", "default"),
    "performance": ("performance", "balance_performance"),
}
# Intel Energy Performance Bias, for CPUs without EPP: 0 fast, 15 frugal.
EPB = {"power-saver": 15, "balanced-battery": 8, "balanced": 6, "performance": 0}
PROFILES = tuple(EPP)

STEP = 100_000  # kHz between two choices when the driver has no list of its own.
# Below this a fixed frequency would make the desktop crawl.
SLOWEST_FIXED = 1_000_000
SLOWEST_SHARE = 0.35


def clean_model(name):
    """'Intel(R) Core(TM) i5-7500T CPU @ 2.70GHz' -> 'Intel Core i5-7500T'"""
    name = re.sub(r"\((?:R|TM)\)", "", name, flags=re.I)
    name = re.sub(r"^\d+(?:st|nd|rd|th) Gen\s+", "", name)
    name = re.sub(r"\s+(?:CPU\s*)?@.*|\s+\d+-Core Processor|\s+with Radeon.*", "", name)
    return " ".join(name.split())


@dataclass
class Policy:
    """One cpufreq policy: a group of CPUs that share a frequency."""

    path: str
    cpus: list
    driver: str
    governors: list
    epp_values: list
    hw_min: int  # kHz
    hw_max: int
    base: int = 0
    kind: str = ""  # "performance", "efficiency", "low-power" or ""
    listed: list = field(default_factory=list)  # The driver's own frequencies.
    saved: dict = field(default_factory=dict)

    def choices(self):
        """Frequencies that may be fixed: all that the processor has, except
        those that are too slow for a usable system."""
        floor = min(self.hw_max, max(
            self.hw_min, SLOWEST_FIXED, int(self.hw_max * SLOWEST_SHARE)))
        steps = self.listed or range(
            -(-floor // STEP) * STEP, self.hw_max + 1, STEP)
        return sorted({khz for khz in steps if floor <= khz <= self.hw_max}
                      | {self.hw_max})

    @property
    def active(self):
        return set(self.governors) == {"powersave", "performance"} and (
            self.driver in ("intel_pstate", "amd-pstate-epp", "amd_pstate_epp")
        )


class Cpu:
    def __init__(self, fs=None):
        self.fs = fs or Sysfs()
        self._read_identity()
        self._find_policies()
        self._find_turbo()
        self._save_state()

    # ---- detection -----------------------------------------------------

    def _read_identity(self):
        info = {}
        for line in (self.fs.read("/proc/cpuinfo", "") or "").splitlines():
            key, _, value = line.partition(":")
            if not key.strip():
                break  # The first CPU block is enough.
            info[key.strip()] = value.strip()
        self.vendor = VENDORS.get(info.get("vendor_id", ""), info.get("vendor_id", ""))
        self.model = clean_model(info.get("model name", ""))
        self.family = info.get("cpu family", "")
        number = info.get("model", "")
        self.model_number = int(number) if number.isdigit() else 0

        self.online = parse_cpu_list(self.fs.read(f"{CPU_DIR}/online", ""))
        cores = set()
        for cpu in self.online:
            topology = f"{CPU_DIR}/cpu{cpu}/topology"
            package = self.fs.read(f"{topology}/physical_package_id", "0")
            core = self.fs.read(f"{topology}/core_id", str(cpu))
            die = self.fs.read(f"{topology}/die_id", "0")
            cores.add((package, die, core))
        self.core_count = len(cores)

    def _core_kinds(self):
        kinds = {}
        for name, kind in (
            ("cpu_core", "performance"),
            ("cpu_atom", "efficiency"),
            ("cpu_lowpower", "low-power"),
        ):
            for cpu in parse_cpu_list(self.fs.read(f"/sys/devices/{name}/cpus", "")):
                kinds[cpu] = kind
        return kinds

    def _find_policies(self):
        kinds = self._core_kinds()
        self.policies = []
        for path in self.fs.glob(f"{CPU_DIR}/cpufreq/policy*"):
            read = lambda name, default="": self.fs.read(f"{path}/{name}", default)
            low = self.fs.read_int(f"{path}/cpuinfo_min_freq")
            high = self.fs.read_int(f"{path}/cpuinfo_max_freq")
            cpus = parse_cpu_list(read("related_cpus") or read("affected_cpus"))
            if low is None or high is None or not cpus:
                continue
            self.policies.append(Policy(
                path=path,
                cpus=cpus,
                driver=read("scaling_driver"),
                governors=read("scaling_available_governors").split(),
                epp_values=read("energy_performance_available_preferences").split(),
                hw_min=low,
                hw_max=high,
                base=self.fs.read_int(f"{path}/base_frequency", 0) or 0,
                kind=kinds.get(cpus[0], ""),
                listed=[int(v) for v in read(
                    "scaling_available_frequencies").split() if v.isdigit()],
            ))
        self.epb_paths = [
            path for path in self.fs.glob(f"{CPU_DIR}/cpu[0-9]*/power/energy_perf_bias")
        ]

    def _find_turbo(self):
        """Pick the switch: Intel's own, the global one, or one per policy."""
        self.turbo_paths, self.turbo_inverted = [], False
        if self.fs.exists(NO_TURBO):
            self.turbo_paths, self.turbo_inverted = [NO_TURBO], True
        elif self.fs.exists(BOOST):
            self.turbo_paths = [BOOST]
        else:
            self.turbo_paths = [
                f"{p.path}/boost" for p in self.policies
                if self.fs.exists(f"{p.path}/boost")
            ]

    def _save_state(self):
        """Remember what we found, so that stopping the service restores it."""
        for policy in self.policies:
            for name in ("scaling_governor", "energy_performance_preference",
                         "scaling_min_freq", "scaling_max_freq"):
                value = self.fs.read(f"{policy.path}/{name}")
                if value:
                    policy.saved[name] = value
        self._saved_turbo = {p: self.fs.read(p) for p in self.turbo_paths}
        self._saved_hwp_boost = self.fs.read(HWP_BOOST)
        self._saved_epb = {p: self.fs.read(p) for p in self.epb_paths}

    def rescan(self):
        """The driver was started again: its limits may be new, but what we have
        to restore at the end is still the state from the beginning."""
        saved = {p.path: p.saved for p in self.policies}
        self._find_policies()
        for policy in self.policies:
            policy.saved = saved.get(policy.path, {})

    # ---- facts for the interface ---------------------------------------

    @property
    def driver(self):
        return self.policies[0].driver if self.policies else ""

    @property
    def control(self):
        if not self.policies:
            return "none"
        return "active" if all(p.active for p in self.policies) else "governed"

    @property
    def controllable(self):
        return bool(self.policies)

    @property
    def has_epp(self):
        return any(p.epp_values for p in self.policies)

    @property
    def has_turbo(self):
        return bool(self.turbo_paths)

    def turbo(self):
        """True, False, or None if the CPU offers no switch."""
        values = [self.fs.read_int(p) for p in self.turbo_paths]
        values = [v for v in values if v is not None]
        if not values:
            return None
        on = any(values)
        return not on if self.turbo_inverted else on

    def describe(self):
        return {
            "vendor": self.vendor,
            "model": self.model,
            "family": self.family,
            "cores": self.core_count,
            "threads": len(self.online),
            "driver": self.driver,
            "control": self.control,
            "has_epp": self.has_epp,
            "has_epb": bool(self.epb_paths),
            "has_turbo": self.has_turbo,
            "has_quick": self._saved_hwp_boost is not None,
            "min_khz": min((p.hw_min for p in self.policies), default=0),
            "max_khz": max((p.hw_max for p in self.policies), default=0),
            "base_khz": max((p.base for p in self.policies), default=0),
            "fixed": self.fixed_choices(),
            "kinds": {
                str(cpu): p.kind for p in self.policies for cpu in p.cpus if p.kind
            },
        }

    def fixed_choices(self):
        """{kind of core: [kHz, ...]}, kinds as text because of JSON."""
        found = {}
        for policy in self.policies:
            found.setdefault(policy.kind, set()).update(policy.choices())
        return {kind: sorted(values) for kind, values in found.items()}

    def state(self):
        policy = self.policies[0] if self.policies else None
        read = lambda name: self.fs.read(f"{policy.path}/{name}", "") if policy else ""
        return {
            "governor": read("scaling_governor"),
            "epp": read("energy_performance_preference"),
            "turbo": self.turbo(),
            "limit_khz": max(
                (self.fs.read_int(f"{p.path}/scaling_max_freq", 0)
                 for p in self.policies), default=0),
        }

    # ---- control -------------------------------------------------------

    def apply(self, profile, turbo=True, max_percent=100, fixed=None, quick=None):
        """Apply a profile and return a list of problems (empty = all applied).
        quick: speed up at once after waiting for a disk or the network (Intel
        HWP dynamic boost); None leaves the switch alone.
        fixed holds a frequency in kHz for each kind of core that must not vary.

        The order matters: switching turbo can move the limits, and the
        "performance" governor locks EPP, so the governor goes first.
        """
        if profile not in PROFILES:
            raise ValueError(f"Unknown profile: {profile}")
        problems = []
        if not self.policies:
            return ["no-driver"]

        if self.has_turbo:
            value = int(turbo != self.turbo_inverted)
            for path in self.turbo_paths:
                self._set(path, value, problems)

        if quick is not None and self._saved_hwp_boost is not None:
            self._set(HWP_BOOST, int(quick), problems)

        for policy in self.policies:
            governor = self._governor(policy, profile)
            if governor:
                self._set(f"{policy.path}/scaling_governor", governor, problems)
            if policy.epp_values:
                locked = policy.active and governor == "performance"
                epp = next((v for v in EPP[profile] if v in policy.epp_values), None)
                if epp and not locked:
                    self._set(f"{policy.path}/energy_performance_preference",
                              epp, problems)
            self._set_limits(policy, max_percent, (fixed or {}).get(policy.kind),
                             problems)

        if self.epb_paths and not self.has_epp:
            for path in self.epb_paths:
                self._set(path, EPB[profile], problems)
        return problems

    @staticmethod
    def _governor(policy, profile):
        if profile == "performance" and "performance" in policy.governors:
            return "performance"
        if policy.active:
            return "powersave"
        return next((g for g in DYNAMIC_GOVERNORS if g in policy.governors), None)

    def _set_limits(self, policy, max_percent, fixed, problems):
        percent = max(10, min(100, int(max_percent)))
        high = max(policy.hw_min, policy.hw_max * percent // 100)
        low = policy.hw_min
        if fixed:
            # The nearest real choice, in case the settings are from another CPU.
            fixed = min(policy.choices(), key=lambda khz: abs(khz - fixed))
            low = high = min(high, fixed)
        low_path, high_path = (f"{policy.path}/scaling_{n}_freq" for n in ("min", "max"))
        # The floor must never be above the ceiling, not even for a moment.
        # The kernel may round, or cap at the base frequency without turbo.
        steps = [(low_path, low), (high_path, high)]
        if low > self.fs.read_int(high_path, 0):
            steps.reverse()
        for path, value in steps:
            self._set(path, value, problems, verify=False)
        actual = self.fs.read_int(high_path, 0)
        if percent < 100 and actual > high * 1.05:
            problems.append(high_path)

    def _set(self, path, value, problems, verify=True):
        value = str(value)
        if self.fs.read(path) == value:
            return
        try:
            self.fs.write(path, value)
        except OSError as error:
            problems.append(f"{path}: {error.strerror or error}")
            return
        if verify and self.fs.read(path) != value:
            problems.append(f"{path}: not accepted")

    def restore(self):
        """Put back what was there before the service started."""
        problems = []
        for path, value in self._saved_turbo.items():
            if value:
                self._set(path, value, problems)
        if self._saved_hwp_boost:
            self._set(HWP_BOOST, self._saved_hwp_boost, problems)
        for policy in self.policies:
            for name in ("scaling_governor", "energy_performance_preference",
                         "scaling_min_freq", "scaling_max_freq"):
                locked = (name == "energy_performance_preference" and policy.active
                          and policy.saved.get("scaling_governor") == "performance")
                if name in policy.saved and not locked:
                    self._set(f"{policy.path}/{name}", policy.saved[name],
                              problems, verify=False)
        if not self.has_epp:
            for path, value in self._saved_epb.items():
                if value:
                    self._set(path, value, problems)
        return problems
