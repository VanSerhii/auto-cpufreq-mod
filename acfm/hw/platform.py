"""The maker's own mode for cooling, noise and power, on many laptops and on
some desktops: the "platform profile" of the kernel.

Lessons that other programs have paid for:
  * Write only when something has to change; a write can wake a sleeping
    graphics card.
  * Do not fight with the Fn key: what the user picks there stays until the
    mode changes.
  * Some HP models refuse every read and the kernel logs each try: ask once.
"""
LEGACY = "/sys/firmware/acpi/platform_profile"  # Speaks for all drivers at once.
CLASS = "/sys/class/platform-profile/platform-profile-*"

# From quiet to fast, as the kernel names them.
NAMES = ("low-power", "cool", "quiet", "balanced", "balanced-performance",
         "performance", "max-power")
# Mode -> best match first. "max-power" may exceed the battery: only by hand.
MATCH = {
    "power-saver": ("low-power", "quiet", "cool", "balanced"),
    "balanced-battery": ("balanced", "quiet", "cool"),
    "balanced": ("balanced", "balanced-performance", "cool"),
    "performance": ("performance", "balanced-performance", "balanced"),
}
SILENT = ("low-power", "quiet")
LOOK_AGAIN = 5  # Ticks between two readings.


class Platform:
    def __init__(self, fs):
        self.fs, self.path, self.choices = fs, None, []
        single = fs.glob(CLASS)
        for path, choices in ((LEGACY, f"{LEGACY}_choices"),
                              *((f"{p}/profile", f"{p}/choices") for p in single[:1]
                                if len(single) == 1)):
            offered = [n for n in fs.read(choices, "").split() if n in NAMES]
            if offered and fs.exists(path):
                self.path = path
                self.choices = sorted(offered, key=NAMES.index)
                break
        self.now = self.fs.read(self.path) if self.path else None
        self.readable = self.now is not None
        self.stock = self.now if self.now in self.choices else None
        self.wanted, self._age, self.refused = None, 0, False

    def match(self, profile, hot=False):
        """The choice of this computer for a mode, or None."""
        names = MATCH.get(profile, ())
        if hot:  # Quiet fans are the wrong answer to heat.
            names = ("cool", "balanced", *(n for n in names if n not in SILENT))
        return next((n for n in names if n in self.choices), None)

    def apply(self, setting, profile, hot=False):
        """setting: "auto" = by mode, "keep" = hands off, or one of the names."""
        if not self.choices:
            return []
        self._look()
        if setting == "keep":
            self.wanted = None
            return []
        target = setting if setting in self.choices else self.match(profile, hot)
        if target is None or target == self.wanted:
            return []  # Also when the Fn key has changed it since.
        self.wanted, self.refused = target, False
        if self.now == target:
            return []
        try:
            self.fs.write(self.path, target)
        except OSError as error:
            self.refused = True
            return [f"{self.path}: {error.strerror or error}"]
        self._age = 0
        self.now = self.fs.read(self.path, target) if self.readable else target
        return []

    def _look(self):
        self._age += 1
        if self.readable and self._age >= LOOK_AGAIN:
            self._age = 0
            self.now = self.fs.read(self.path)
            self.readable = self.now is not None

    def state(self):
        return {"now": self.now, "by_hand": bool(
            self.wanted and self.readable and not self.refused and self.now != self.wanted)}

    def restore(self):
        if self.stock and self.wanted and self.now != self.stock:
            try:
                self.fs.write(self.path, self.stock)
            except OSError as error:
                return [f"{self.path}: {error.strerror or error}"]
        return []
