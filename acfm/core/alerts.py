"""What the user should know at once: too hot, a dead fan, an empty battery soon.

Each reason has to last for a while, is told once, and comes again only after
it was over.
"""
HOT_BELOW, COOLED = 3, 12    # Degrees below the critical temperature.
FAN_NEEDED, FAN_TURNED = 72, 300
MORE, MORE_WATTS = 1.6, 4    # Times the usual draw, and at least so many watts more.
LASTS = {"hot": 12, "fan": 40, "drain": 300}
PAUSE = 900


class Alerts:
    def __init__(self):
        self.last, self._since, self._told, self._turned = None, {}, {}, False

    def _reasons(self, sample, critical, usual, draw):
        heat, fan = sample["temperature"], sample["fan"]
        if fan is not None and fan >= FAN_TURNED:
            self._turned = True
        held = "hot" in self._told and self._told["hot"][1]
        yield "hot", heat is not None and heat >= (critical or 100) - (
            COOLED if held else HOT_BELOW), heat
        # Many fans rest while it is cool. One without a cable has never turned.
        yield "fan", self._turned and fan == 0 and heat is not None and (
            heat >= FAN_NEEDED), heat
        yield "drain", bool(draw and usual and not sample["on_ac"]
                            and draw >= usual * MORE and draw >= usual + MORE_WATTS), draw

    def update(self, sample, critical, usual, draw, wanted, now, wall, program=""):
        """The newest warning: {id, kind, value, program}, or None."""
        for kind, present, value in self._reasons(sample, critical, usual, draw):
            told_at, going = self._told.get(kind, (None, False))
            if not present:
                self._since.pop(kind, None)
                if going:
                    self._told[kind] = told_at, False
                continue
            since = self._since.setdefault(kind, now)
            if going or now - since < LASTS[kind] or not wanted.get(kind) or (
                    told_at is not None and now - told_at < PAUSE):
                continue
            self._told[kind] = now, True
            self.last = {"id": wall, "kind": kind, "value": value,
                         "usual": usual if kind == "drain" else None,
                         "program": program if kind == "drain" else ""}
        return self.last
