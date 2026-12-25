"""Thermal guard: lowers the frequency limit while the CPU stays too hot."""

STEPS = (100, 80, 65, 50)  # Percent of the top frequency; index 0 = no limit.
HOT_SECONDS = 4      # Short peaks are normal and must not trigger the guard.
ESCALATE_SECONDS = 10
COOL_SECONDS = 15
COOL_MARGIN = 10     # Degrees below the limit before stepping back.
FALLBACK_LIMIT = 90
BELOW_CRITICAL = 7


def default_limit(critical):
    """A limit just under the CPU's own critical temperature."""
    if not critical:
        return FALLBACK_LIMIT
    return max(70, min(98, int(critical) - BELOW_CRITICAL))


class ThermalGuard:
    def __init__(self):
        self.step = 0
        self._since = None   # When the current hot or cool stretch began.
        self._trend = None

    @property
    def max_percent(self):
        return STEPS[self.step]

    @property
    def active(self):
        return self.step > 0

    def reset(self):
        self.__init__()

    def update(self, temperature, limit, now):
        if temperature is None:
            # Without a reading, keep the present step: it is the safe side.
            self._trend = None
            return self.step
        if temperature >= limit:
            trend = "hot"
        elif temperature <= limit - COOL_MARGIN:
            trend = "cool"
        else:
            trend = None
        if trend != self._trend:
            self._trend, self._since = trend, now
        held = now - self._since if self._since is not None else 0
        if trend == "hot" and self.step < len(STEPS) - 1:
            if held >= (ESCALATE_SECONDS if self.step else HOT_SECONDS):
                self.step, self._since = self.step + 1, now
        elif trend == "cool" and self.step and held >= COOL_SECONDS:
            self.step, self._since = self.step - 1, now
        return self.step
