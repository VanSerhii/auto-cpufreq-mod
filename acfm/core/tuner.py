"""Automatic overclocking: careful steps, each one measured under full load.

The tuner only decides. The window makes the load, the service applies each
step for a short time, and the thermal guard stays in charge all the time.
"""
from dataclasses import dataclass

MARGIN = 6          # Degrees that must stay free below the thermal guard.
POWER_STEP = 1.1
NEAR_LIMIT = 0.92   # The load takes at least this share of the limit: it matters.
WORTH_IT = 1.01     # A step must bring one percent, or it only makes heat.
AUTO_STEPS = 5      # The manual mode goes further.


@dataclass
class Measured:
    khz: float
    temperature: float
    power: float = None
    failed: bool = False  # A wrong result under load.


class Tuner:
    """Use: while tuner.values is not None: measure them, then feed()."""

    def __init__(self, offer, guard_limit):
        self.offer = offer
        self.hottest = guard_limit - MARGIN
        self.values = {}      # To measure next; {} is the stock state.
        self.best = {}
        self.stock = self.reached = None
        self.phase = "stock"
        self.ending = ""      # Why it went no further.
        self.log = []

    def feed(self, result):
        self.log.append((dict(self.values), result))
        if self.phase == "stock":
            self.stock = self.reached = result
            if result.failed or result.temperature > self.hottest:
                return self._finish("unstable" if result.failed else "hot")
            self.phase = "power"
            return self._next_power(result)
        if self.phase == "final":
            good = not result.failed and result.temperature <= self.hottest + MARGIN / 2
            if good:
                self.reached = result
            else:
                self.best, self.ending = {}, "unstable" if result.failed else "hot"
            self.values = None
            return None
        good = not result.failed and result.temperature <= self.hottest
        better = result.khz >= self.reached.khz * WORTH_IT
        if good and better:
            self.best, self.reached = dict(self.values), result
            return self._next_power(result) if self.phase == "power" else self._next_ratio()
        if result.failed:
            # One more step back: the last good one is too close to the edge.
            steps = max(0, self.best.get("steps", 0) - 1)
            self.best = {**self.best, "steps": steps}
            return self._finish("unstable")
        if self.phase == "power" and good:
            return self._next_ratio()  # Power is not what holds it back.
        return self._finish("hot" if not good else "no-gain")

    def _next_power(self, result):
        limits = self.offer["power"]
        now = self.best.get("pl1", limits.get("pl1", {}).get("stock", 0))
        if not now or result.power is None or result.power < now * NEAR_LIMIT:
            return self._next_ratio()
        high = limits["pl1"]["high"]
        if now >= high:
            return self._next_ratio()
        values = {**self.best, "pl1": min(high, max(now + 1, round(now * POWER_STEP)))}
        if "pl2" in limits:
            short = limits["pl2"]
            values["pl2"] = min(short["high"], max(short["stock"], values["pl1"]))
            values["pl1"] = min(values["pl1"], values["pl2"])
            if values["pl1"] <= now:
                return self._next_ratio()
        self.phase, self.values = "power", values
        return None

    def _next_ratio(self):
        steps = self.best.get("steps", 0) + 1
        if steps > min(AUTO_STEPS, self.offer["steps"]):
            return self._finish("no-gain" if self.offer["steps"] == 0 else "end")
        self.phase, self.values = "ratio", {**self.best, "steps": steps}
        return None

    def _finish(self, reason):
        self.ending = reason
        self.best = {k: v for k, v in self.best.items() if v}
        self.phase, self.values = "final", (dict(self.best) or None)
        return None

    @property
    def gain(self):
        """Percent more speed under full load."""
        if not self.best or not self.stock or not self.stock.khz:
            return 0.0
        return (self.reached.khz / self.stock.khz - 1) * 100


class CoolTuner:
    """Searches the lowest safe voltage in the same way as Tuner."""

    FIRST, STEP, LAST = 20, 10, 100  # mV
    MARGIN = 20  # mV given back: light work can be harder than full load.

    def __init__(self, deepest):
        self.last = min(self.LAST, deepest)
        self.values, self.best = {}, {}
        self.stock = self.reached = None
        self.phase, self.ending = "stock", ""

    def feed(self, result):
        now = self.values.get("uv", 0)
        if self.phase == "stock":
            self.stock = self.reached = result
            if result.failed:
                self.ending, self.values = "unstable", None
                return
            self.phase, self.values = "volts", {"uv": self.FIRST}
        elif self.phase == "final":
            if result.failed:
                self.best, self.ending = {}, "unstable"
            else:
                self.reached = result
            self.values = None
        elif result.failed or now + self.STEP > self.last:
            self.ending = "unstable" if result.failed else "end"
            good = now - self.STEP if result.failed else now
            safe = good - self.MARGIN
            self.best = {"uv": safe} if safe >= 10 else {}
            self.phase, self.values = "final", (dict(self.best) or None)
        else:
            self.values = {"uv": now + self.STEP}

    @property
    def degrees(self):
        return self.stock.temperature - self.reached.temperature if self.stock else 0

    @property
    def watts(self):
        if not self.stock or None in (self.stock.power, self.reached.power):
            return None
        return self.stock.power - self.reached.power
