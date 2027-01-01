"""The fan at full speed, on Dell computers whose firmware gives it back again.

Their firmware knows four states of a fan: off, slow, fast, and "automatic". The
driver of the kernel shows the last one as pwm1_enable = 2; writing 1 means full
speed, and 2 gives the fan back. Measured on an OptiPlex 3050: automatic 1990
turns at rest, slow 2050, full 4350 after 15 seconds.

Nothing but full speed is offered. "Slow" can be less than the firmware would
choose under load, and a fan at full speed can do no harm but noise, whatever
happens to this program. Other Dells need separate commands to switch the
firmware off; the kernel warns of them, and they cannot be read: not used here.
"""
NAME = "dell_smm"
FULL, AUTOMATIC = 1, 2
LOOK_AGAIN = 6  # Seconds. Each question stops the whole system for a moment.


class FanBoost:
    def __init__(self, fs, clock, on=False):
        self.fs, self.clock = fs, clock
        self.active, self._at = False, None
        self.find(on)

    def find(self, on=False):
        """While the fan is at full speed the firmware of some does not tell its
        state. If the service was killed then, the setting still knows it."""
        self.paths = [
            path for chip in self.fs.glob("/sys/class/hwmon/hwmon*")
            if self.fs.read(f"{chip}/name") == NAME
            for path in self.fs.glob(f"{chip}/pwm*_enable")
            if on or self._automatic(path)]

    def _automatic(self, path):
        return self.fs.read(path) == str(AUTOMATIC)

    def apply(self, on):
        if not self.paths or not on and not self.active:
            return []
        now = self.clock()
        if on and self._at is not None and 0 <= now - self._at < LOOK_AGAIN:
            return []
        self._at = now if on else None
        # The firmware takes the fan back after a sleep, for example.
        wanted = [p for p in self.paths if not on or not self.active or self._automatic(p)]
        problems = []
        for path in wanted:
            try:
                self.fs.write(path, FULL if on else AUTOMATIC)
            except OSError as error:
                problems.append(f"{path}: {error.strerror or error}")
        self.active = on or bool(problems)  # Not given back yet: try again.
        return problems

    def restore(self):
        return self.apply(False)
