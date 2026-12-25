"""Stops charging early, so that the battery of a laptop lasts for more years.

Uses only what the kernel offers for all makers, best first:
  percent  charge_control_end_threshold: any limit, for example 80 %
  fixed    "Long_Life" in charge_types, or conservation_mode on older Lenovo
           IdeaPads: the maker has set the limit, it is only on or off
"""
SUPPLY = "/sys/class/power_supply"
IDEAPAD = "/sys/bus/platform/drivers/ideapad_acpi/VPC2004:*/conservation_mode"
GAP = 5  # Charging starts again this far below the limit, where that can be set.


class ChargeLimit:
    def __init__(self, fs):
        self.fs = fs
        self.ends, self.switches = [], []  # Folders; (path, value on, value off)
        for path in fs.glob(f"{SUPPLY}/*"):
            if fs.read(f"{path}/type") != "Battery" or fs.read(f"{path}/scope") == "Device":
                continue
            types = fs.read(f"{path}/charge_types", "").replace("[", "").replace("]", "").split()
            if fs.exists(f"{path}/charge_control_end_threshold"):
                self.ends.append((path, types))
            elif "Long_Life" in types:
                normal = next((t for t in ("Standard", "Fast") if t in types), types[0])
                self.switches.append((f"{path}/charge_types", "Long_Life", normal))
        if not self.ends and not self.switches:
            self.switches = [(p, "1", "0") for p in fs.glob(IDEAPAD)]
        self.used = False

    @property
    def kind(self):
        return "percent" if self.ends else "fixed" if self.switches else ""

    def apply(self, limit):
        """0 = no limit. Untouched until a limit was wanted for the first time,
        because the user may have set one in the BIOS or in GNOME."""
        if not limit and not self.used:
            return []
        self.used = True
        problems = []
        for path, types in self.ends:
            if "Custom" in types:  # Dell: the limits count only in this mode.
                self._set(f"{path}/charge_types",
                          "Custom" if limit else "Standard" if "Standard" in types
                          else types[0], problems)
            start, end = f"{path}/charge_control_start_threshold", limit or 100
            begin = max(0, end - GAP) if limit else 0
            steps = [(f"{path}/charge_control_end_threshold", end)]
            if self.fs.exists(start):
                # The start must never be above the end, not even for a moment.
                lower = begin < (self.fs.read_int(start) or 0)
                steps.insert(0 if lower else 1, (start, begin))
            for name, value in steps:
                self._set(name, value, problems if name.endswith("end_threshold") else [])
        for path, on, off in self.switches:
            self._set(path, on if limit else off, problems)
        if not limit and not problems:
            self.used = False
        return problems

    def _set(self, path, value, problems):
        def now():
            text = self.fs.read(path, "")
            return text.partition("[")[2].partition("]")[0] or text

        if now() == str(value):
            return
        try:
            self.fs.write(path, value)
        except OSError as error:
            problems.append(f"{path}: {error.strerror or error}")
            return
        if now() != str(value):
            problems.append(f"{path}: {value} not accepted")
