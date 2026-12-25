"""The second way to control turbo: the program watches the load itself.

The idea is that of auto-cpufreq by Adnan Hodzic; this is an own, simpler
version. Turbo is on only while there is work, and pauses when it gets warm.
"""
BUSY = 20           # Percent of the whole processor ...
BUSY_CORE = 60      # ... or of its busiest core: then turbo goes on at once.
QUIET_SECONDS = 6   # So long there must be little work before it goes off.
WARM = 8            # Degrees below the thermal guard where turbo pauses.
COOLED = 14


class TurboWatcher:
    def __init__(self):
        self.turbo, self.why = False, "idle"
        self._quiet_since, self._warm = None, False

    def update(self, load, cores, temperature, guard_limit, now):
        if temperature is not None:
            if temperature >= guard_limit - WARM:
                self._warm = True
            elif temperature <= guard_limit - COOLED:
                self._warm = False
        busy = (load or 0) >= BUSY or max(
            (c for c in cores if c is not None), default=0) >= BUSY_CORE
        if busy:
            self._quiet_since = None
        elif self._quiet_since is None:
            self._quiet_since = now
        working = busy or (self.why == "load" and now - self._quiet_since < QUIET_SECONDS)
        self.why = ("warm" if self._warm else "load") if working else "idle"
        self.turbo = self.why == "load"
        return self.turbo
