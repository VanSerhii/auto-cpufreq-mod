"""The processor of this computer, taken apart: board, die with its cores, lid.

Seen at an angle. Each layer is drawn flat and laid down with an ordinary
turn-and-squash transform, which every renderer of GTK can do, so it looks the
same without a graphics card. The plan of the die is a scheme: the numbers of
cores, caches and dies are real, their places are not.
"""
import math
from gettext import gettext as _

from gi.repository import Adw, Gsk, Gtk

from . import labels
from .art import (Living, box, fade, heat, heat_stops, mix, picture, point, put, rgba,
                  rounded)
from .scenes import core_load, warmth

WHITE, BLACK = rgba("#ffffff"), rgba("#000000")
GOLD = rgba("#d9ad55")
STEEL = (rgba("#dfe2e8"), rgba("#a9adb8"), rgba("#c8ccd4"), rgba("#8b909c"))
COPPER = (rgba("#e2a27a"), rgba("#b56c43"), rgba("#d08a5e"), rgba("#8f4f2e"))
GREEN, BLUE = rgba("#1d6b4b"), rgba("#1c4a63")
SILICON = rgba("#23253a")
GRAPHICS, CACHE, OUTSIDE = rgba("#3a6ea5"), rgba("#5b4b8a"), rgba("#3b4256")
TURN, PITCH = -0.47, 0.60  # Radians to the left; how flat it lies.
WIDE = 760


def plan(chip, cpus):
    """The parts of the package: [(name, x, y, w, h, cores)], in units of a
    package that is 200 wide; cores are indexes into chip["core_cpus"]."""
    count = len(chip["core_cpus"]) or max(1, len(cpus))
    cores = list(range(count))
    layout = chip["layout"]
    if layout == "pch":
        return 236, 150, [("cpu", -88, -36, 104, 72, cores), ("pch", 34, -27, 50, 54, [])]
    if layout == "tiles":
        return 236, 170, [("cpu", -78, -44, 84, 88, cores), ("soc", 8, -44, 40, 88, []),
                          ("gpu", 50, -44, 32, 52, []), ("io", 50, 10, 32, 34, [])]
    if layout == "chiplets":
        dies = max(1, math.ceil(count / 8))
        share = math.ceil(count / dies)
        side = 196 if dies <= 2 else 236
        found = [("io", -62, 6, 124, 48, [])] if dies <= 2 else [("io", -34, -52, 68, 104, [])]
        for index in range(min(dies, 12)):
            part = cores[index * share:(index + 1) * share]
            if dies <= 2:
                x = -31 if dies == 1 else -66 + 70 * index
                found.append(("cpu", x, -58, 62, 52, part))
            else:
                column, row = index % 2, index // 2
                rows = math.ceil(min(dies, 12) / 2)
                tall = 150 / rows
                found.append(("cpu", -98 if column == 0 else 42, -75 + row * tall, 56,
                              tall - 6, part))
        return side, side, found
    side = 236 if chip["kind"] == "server" else 190
    big = min(1.0, 0.76 + 0.03 * count)
    w, h = (126 * big, 92 * big) if chip["kind"] != "server" else (130, 118)
    return (side, side if chip["kind"] != "mobile" else 150,
            [("cpu", -w / 2, -h / 2, w, h, cores)])


class ChipScene(Living):
    __gtype_name__ = "AcfmChipScene"

    def __init__(self):
        super().__init__(height=500, min_width=300)
        self.facts, self.now, self.details = None, None, {}
        self.lift, self.turn, self.pitch = 0.0, TURN, PITCH
        self._shown, self.apart = False, True
        self._spring = Adw.SpringAnimation.new(
            self, 0, 1, Adw.SpringParams.new(0.72, 1.0, 70),
            Adw.CallbackAnimationTarget.new(self._on_lift))
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_pointer)
        motion.connect("leave", lambda _c: self._on_pointer(None, None, None))
        self.add_controller(motion)
        self.connect("map", self._on_map)

    def height_for(self, width):
        return 500 if width >= WIDE else 482 + 78 + 4 * 78

    def set_facts(self, facts):
        self.facts = facts
        self.queue_resize()

    def update(self, snapshot, details):
        sample = snapshot["sample"]
        self.now, self.details = snapshot, details or {}
        speeds, volts = sample["core_khz"], self.details.get("volts") or {}
        self.show(
            cores={k: v or 0 for k, v in sample["core_load"].items()}, speeds=dict(speeds),
            speed=max(speeds.values(), default=None),
            volts=max(volts.values(), default=None), temperature=sample["temperature"],
            power=sample["power"], load=sample["load"])
        self.describe(", ".join([self.facts["model"] if self.facts else "", *(
            f"{title}: {value}" for title, value, _n, _p, _k in self._readings())]))
        share = self._share(sample["power"]) if self.facts else 0
        self.live({"light": 0.45 * (0.5 + share), "data": 0.63, "warmth": 0.32,
                   "shine": 0.45})

    def _share(self, power):
        return max(0.05, min(1, (power or 0) / self.facts["power_scale"]))

    # ---- taking apart, turning ------------------------------------------------

    def _on_map(self, _widget):
        if not self._shown:  # Once: the lid comes off as the page opens.
            self._shown = True
            self.open(self.apart)

    def open(self, apart):
        self.apart = apart
        self._spring.set_value_from(self.lift)
        self._spring.set_value_to(1.0 if apart else 0.0)
        self._spring.reset()
        self._spring.play()

    def _on_lift(self, value):
        self.lift = value
        self.queue_draw()

    def _on_pointer(self, _controller, x, y):
        """It turns a little after the pointer."""
        goal = (TURN, PITCH) if x is None else (
            TURN + 0.42 * (x / max(1, self.get_width()) - 0.35),
            PITCH + 0.16 * (y / max(1, self.get_height()) - 0.5))
        self.turn += (goal[0] - self.turn) * (1 if x is None else 0.35)
        self.pitch += (goal[1] - self.pitch) * (1 if x is None else 0.35)
        self.queue_draw()

    # ---- geometry ---------------------------------------------------------------

    def _spot(self, x, y, z=0):
        """A place in the package on the screen."""
        cos, sin = math.cos(self.turn), math.sin(self.turn)
        x, y = x * self.scale, y * self.scale
        return (self.cx + x * cos - y * sin,
                self.cy + (x * sin + y * cos) * self.pitch
                - z * self.scale * math.sqrt(1 - self.pitch ** 2))

    def _lay(self, paint, z):
        """From here on everything is drawn flat at this height, until restore()."""
        paint.to.save()
        paint.to.translate(point(self.cx, self.cy - z * self.scale * math.sqrt(
            1 - self.pitch ** 2)))
        paint.to.scale(1, self.pitch)
        paint.to.rotate(math.degrees(self.turn))
        paint.to.scale(self.scale, self.scale)

    def _slab(self, paint, x, y, w, h, low, high, color):
        """The sides of a plate that can be seen from here."""
        corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        cos, sin = math.cos(self.turn), math.sin(self.turn)
        for index, (nx, ny) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            if nx * sin + ny * cos <= 0:
                continue
            a, b = corners[index], corners[(index + 1) % 4]
            path = Gsk.PathBuilder.new()
            path.move_to(*self._spot(*a, low))
            path.line_to(*self._spot(*b, low))
            path.line_to(*self._spot(*b, high))
            path.line_to(*self._spot(*a, high))
            path.close()
            light = 0.5 + 0.5 * (nx * cos - ny * sin)
            paint.fill(path.to_path(), mix(color, BLACK, 0.62 - 0.34 * light))

    # ---- picture ------------------------------------------------------------------

    def draw(self, paint, width, height):
        if not self.facts or not self.now or not self.values:
            return
        wide = width >= WIDE
        area = width * 0.60 if wide else width
        chip = self.facts["chip"]
        w, h, parts = plan(chip, self.facts["kinds"])
        self.scale = min(1.9 if chip["kind"] == "mobile" else 1.72, (area - 50) / 262)
        self.cx, self.cy = area / 2, 352 if wide else 338
        warm = warmth(self.values["temperature"], self.facts["temp_critical"] or 100)

        # Its shadow and its warmth on the desk.
        paint.glow(self.cx, self.cy + 16, w * self.scale * 0.95, h * self.scale * 0.62,
                   fade(BLACK, 0.5 if paint.dark else 0.28))
        paint.glow(self.cx, self.cy, min(self.cx, w * self.scale * 1.05), h * self.scale * 0.8,
                   heat(0.30 + 0.6 * warm, 0.20 + 0.28 * warm))
        self._board(paint, w, h, chip)
        self._traces(paint, w, h, parts)
        for part in parts:
            self._die(paint, part, chip, warm)
        self._cover(paint, w, h, parts, chip)
        if wide:
            self._words(paint, area + 26, 26, width - area - 42)
        else:
            self._words(paint, 20, 482, width - 40)

    def _board(self, paint, w, h, chip):
        color = GREEN if self.facts["vendor"] == "Intel" else BLUE
        x, y = -w / 2, -h / 2
        self._slab(paint, x, y, w, h, -7, 0, color)
        self._lay(paint, 0)
        top = rounded(x, y, w, h, 4)
        paint.fill_gradient(top, box(x, y, w, h), (x, y), (x + w, y + h),
                            [(0, mix(color, WHITE, 0.14)), (1, mix(color, BLACK, 0.22))])
        paint.stroke(top, 0.8, fade(WHITE, 0.22))
        # Capacitors in rows, and the corner that shows how it fits.
        for index in range(int(w / 11)):
            for side in (y + 7, y + h - 11):
                left = x + 9 + index * 11
                if abs(left) > 12:
                    paint.fill(rounded(left, side, 6, 3.6, 0.8), rgba("#b7a487"))
                    paint.fill(rounded(left + 1.6, side, 2.8, 3.6, 0), rgba("#6f5d45"))
        corner = Gsk.PathBuilder.new()
        corner.move_to(x + 5, y + h - 5)
        corner.line_to(x + 16, y + h - 5)
        corner.line_to(x + 5, y + h - 16)
        corner.close()
        paint.fill(corner.to_path(), GOLD)
        paint.to.restore()

    def _traces(self, paint, w, h, parts):
        """Electricity comes in through the board: the more watts, the more light."""
        name, x, y, dw, dh, _cores = next(p for p in parts if p[0] == "cpu")
        share = self._share(self.values["power"])
        self._lay(paint, 0.2)
        lines, lit = 9, []
        for index in range(lines):
            part = (index + 0.5) / lines
            for number, (sx, sy, ex, ey) in enumerate((
                    (-w / 2 + 4, -h / 2 + h * part, x, y + dh * part),
                    (-w / 2 + w * part, h / 2 - 14, x + dw * part, y + dh))):
                paint.line(sx, sy, ex, ey, fade(GOLD, 0.30), 0.7)
                if index / lines > 0.25 + 0.75 * share:
                    continue
                lit.append((sx, sy, ex - sx, ey - sy, index * 0.37 + number * 0.5))
        paint.to.restore()

        def spark(small):
            small.glow(0, 0, 7, 7, fade(heat(0.55 + 0.4 * share), 0.8))
            small.dot(0, 0, 1.5, WHITE)

        light = picture(spark, self)

        def flow(frame):
            self._lay(frame, 0.2)
            for sx, sy, wide, tall, late in lit:
                at = (self.way("light") + late) % 1
                # Softly in and out, or they would pop up at the ends.
                put(frame.to, light, sx + wide * at, sy + tall * at,
                    min(1, 6 * at, 6 * (1 - at)))
            frame.to.restore()

        self.moving(paint, flow)

    def _die(self, paint, part, chip, warm):
        name, x, y, w, h, cores = part
        self._slab(paint, x, y, w, h, 0, 6, SILICON)
        self._lay(paint, 6)
        whole = rounded(x, y, w, h, 2)
        paint.fill(whole, SILICON)
        self._data = []
        if name == "cpu":
            self._cores(paint, x + 2.5, y + 2.5, w - 5, h - 5, cores, chip,
                        chip["layout"] in ("", "pch"))
        else:
            tone = {"gpu": GRAPHICS, "soc": CACHE}.get(name, OUTSIDE)
            paint.fill(rounded(x + 2, y + 2, w - 4, h - 4, 2), fade(tone, 0.8))
            self._circuits(paint, x + 4, y + 4, w - 8, h - 8)
            title = {"pch": "PCH", "gpu": "GPU", "soc": "SoC", "io": "I/O"}[name]
            paint.text(title, x + w / 2, y + h / 2 - 5.5 * paint.text_scale, 8, WHITE, 600, 0.5)
        paint.to.restore()
        data, place = self._data, 0.5 + 0.9 * (self.turn - TURN)
        dot = picture(lambda small: small.dot(0, 0, 1.0, fade(WHITE, 0.85)), self)
        blue, white, pink = (fade(rgba("#7fd6ff"), 0.05), fade(WHITE, 0.24),
                             fade(rgba("#ff9bd2"), 0.07))

        def surface(frame):
            self._lay(frame, 6)
            for left, start, length, late in data:  # Between core and cache.
                part = (self.way("data") + late) % 1
                put(frame.to, dot, left, start + length * part, math.sin(math.pi * part))
            # The rainbow of polished silicon moves as it turns.
            at = place + 0.12 * math.sin(self.way("shine"))
            frame.fill_gradient(whole, box(x, y, w, h), (x, y), (x + w, y + h), [
                (0, fade(blue, 0)), (max(0.01, min(0.97, at - 0.14)), blue),
                (max(0.02, min(0.98, at)), white), (max(0.03, min(0.99, at + 0.14)), pink),
                (1, fade(pink, 0))])
            frame.stroke(whole, 0.6, fade(WHITE, 0.4))
            frame.to.restore()

        self.moving(paint, surface)

    @staticmethod
    def _circuits(paint, x, y, w, h):
        for index in range(1, 6):
            paint.line(x + w * index / 6, y, x + w * index / 6, y + h, fade(WHITE, 0.07), 0.5)
            paint.line(x, y + h * index / 6, x + w, y + h * index / 6, fade(WHITE, 0.07), 0.5)

    def _cores(self, paint, x, y, w, h, cores, chip, alone):
        """Cores on both sides of the shared cache; graphics and the rest beside."""
        if alone:
            if chip["graphics"]:
                wide = w * 0.24
                paint.fill(rounded(x, y, wide - 2, h, 1.5), fade(GRAPHICS, 0.85))
                self._circuits(paint, x, y, wide - 2, h)
                paint.text("GPU", x + wide / 2 - 1, y + h / 2 - 5 * paint.text_scale, 7,
                           WHITE, 600, 0.5)
                x, w = x + wide, w - wide
            wide = w * 0.13
            paint.fill(rounded(x + w - wide + 2, y, wide - 2, h, 1.5), OUTSIDE)
            self._circuits(paint, x + w - wide + 2, y, wide - 2, h)
            w -= wide
        shared = chip["caches"].get("L3") or chip["caches"].get("L2")
        cache = min(15, h * 0.22) if shared else 0
        upper = cores[:math.ceil(len(cores) / 2)]
        rows = [upper, cores[len(upper):]] if len(cores) > 2 else [cores]
        fast = [c for c in cores if self.facts["kinds"].get(
            str(chip["core_cpus"][c][0]), "performance") == "performance"]
        if 0 < len(fast) < len(cores):  # The fast ones above, the frugal ones below.
            rows = [fast, [c for c in cores if c not in fast]]
        tall = (h - cache) / len(rows)
        middle = y + tall if len(rows) == 2 else y + h - cache
        load = (self.values["load"] or 0) / 100
        if shared:
            paint.fill(rounded(x, middle + 1, w - 1, cache - 2, 1.5), fade(CACHE, 0.95))
            name = "L3" if chip["caches"].get("L3") else "L2"
            size = chip["caches"][name][1]
            if len(cores) == len(chip["core_cpus"]):
                name += " " + labels.kibibytes(size)
            if cache > 9:
                paint.text(name, x + w / 2, middle + cache / 2 - 4.6 * paint.text_scale, 6.2,
                           fade(WHITE, 0.95), 600, 0.5)
        for number, members in enumerate(rows):
            if not members:
                continue
            top = y if number == 0 else middle + cache
            # Many cores share a side in several rows.
            lines = max(1, round(math.sqrt(len(members) * tall / w * 0.9)))
            columns = math.ceil(len(members) / lines)
            cw, ch = w / columns, tall / lines
            for index, core in enumerate(members):
                left, up = x + cw * (index % columns), top + ch * (index // columns)
                self._core(paint, left, up, cw - 1.4, ch - 1.4, chip["core_cpus"][core], core)
                if shared and load > 0.02 and self._load(chip["core_cpus"][core]) > 0.06:
                    start, end = up + ch / 2, middle + cache / 2
                    if core % 2 == 0:
                        start, end = end, start
                    self._data.append((left + cw * 0.8, start, end - start, core * 0.31))

    def _load(self, cpus):
        return core_load(self.values["cores"], cpus) / 100

    def _core(self, paint, x, y, w, h, cpus, number):
        level = self._load(cpus)
        kind = self.facts["kinds"].get(str(cpus[0]), "")
        color = heat(0.12 + 0.88 * level ** 0.7)
        tile = rounded(x, y, w, h, 2)
        paint.glow(x + w / 2, y + h / 2, w * 0.8, h * 0.8, fade(color, 0.5 * level))
        paint.fill_gradient(tile, box(x, y, w, h), (x, y), (x + w, y + h),
                            [(0, mix(color, WHITE, 0.12)), (1, mix(color, BLACK, 0.18))])
        paint.stroke(tile, 0.5, fade(WHITE, 0.3 if kind != "efficiency" else 0.7))
        ink = rgba("#1c1020") if level > 0.72 else WHITE
        if w > 22 and h > 17:
            speed = self.values["speeds"].get(str(cpus[0]))
            big = min(9.5, w / 4.2, h / 3.2)
            paint.text(labels.percent(100 * level), x + w / 2,
                       y + h / 2 - big * paint.text_scale * (1.5 if speed else 0.75), big, ink,
                       600, 0.5)
            if speed:
                paint.text(labels.ghz(speed), x + w / 2, y + h / 2 + 1, big * 0.58,
                           fade(ink, 0.85), 500, 0.5)

    def _cover(self, paint, w, h, parts, chip):
        """The metal lid of a desktop processor, or the copper plate of a laptop."""
        lid = chip["kind"] != "mobile"
        lift = 8 + (128 if lid else 104) * self.lift
        if lid:
            cw, ch = w * 0.76, h * 0.76
            x, y, tones = -cw / 2, -ch / 2, STEEL
        else:
            x = min(p[1] for p in parts) - 8
            y = min(p[2] for p in parts) - 8
            cw = max(p[1] + p[3] for p in parts) + 8 - x
            ch = max(p[2] + p[4] for p in parts) + 8 - y
            tones = COPPER
        if self.lift > 0.05:  # Where each corner belongs.
            for spot in ((x, y), (x + cw, y), (x + cw, y + ch), (x, y + ch)):
                paint.line(*self._spot(*spot, 6), *self._spot(*spot, lift),
                           fade(paint.ink, 0.22 * min(1, self.lift)), 1, [2, 5])
        self._slab(paint, x, y, cw, ch, lift, lift + 7, tones[1])
        self._lay(paint, lift + 7)
        plate = rounded(x, y, cw, ch, 6 if lid else 3)
        at = max(0.2, min(0.8, 0.5 + 1.1 * (self.turn - TURN)))
        paint.fill_gradient(plate, box(x, y, cw, ch), (x, y + ch), (x + cw, y),
                            [(0, tones[1]), (at - 0.12, tones[2]), (at, tones[0]),
                             (at + 0.14, tones[2]), (1, tones[3])])
        paint.stroke(plate, 0.8, fade(WHITE, 0.6))
        if lid:
            inner = rounded(x + 7, y + 7, cw - 14, ch - 14, 4)
            paint.stroke(inner, 0.6, fade(BLACK, 0.18))
            ink = fade(rgba("#23252c"), 0.86)
            name = self.facts["model"]
            lines = [(name, min(9.5, 180 / max(1, len(name))), 600)]
            if self.facts["base_khz"]:
                lines.append((labels.ghz(self.facts["base_khz"]), 7.5, 500))
            if chip["codename"]:
                lines.append((f"{chip['codename']}, {chip['year']}", 6.5, 400))
            top = -11 * len(lines)
            for text, size, weight in lines:
                _w, tall = paint.text(text, 0, top, size, ink, weight, 0.5, cw - 18)
                top += tall + 3
        else:
            # The flat heat pipe that leads to the fan.
            pipe = rounded(x + cw * 0.12, y + ch * 0.32, cw * 0.88 + 34, ch * 0.36, 8)
            left, high = x + cw * 0.12, y + ch * 0.32
            paint.fill_gradient(pipe, box(left, high, cw + 34, ch * 0.36), (0, high),
                                (0, high + ch * 0.36),
                                [(0, tones[3]), (0.35, tones[0]), (1, tones[1])])
            warm = warmth(self.values["temperature"], self.facts["temp_critical"] or 100)
            glow = picture(lambda small: small.glow(
                0, 0, 13, 7, fade(heat(0.35 + 0.6 * warm), 0.9)), self)
            for cx, cy in ((x + 6, y + 6), (x + cw - 6, y + 6), (x + 6, y + ch - 6),
                           (x + cw - 6, y + ch - 6)):
                paint.dot(cx, cy, 3, rgba("#c9ccd6"))
                paint.line(cx - 1.6, cy, cx + 1.6, cy, rgba("#555a66"), 0.8)
        paint.to.restore()
        if lid:
            return

        def warmth_flows(frame):
            self._lay(frame, lift + 7)
            for index in range(4):  # On its way to the fan.
                part = (self.way("warmth") + index / 4) % 1
                put(frame.to, glow, left + (cw * 0.88 + 30) * part, high + ch * 0.18,
                    math.sin(math.pi * part))
            frame.to.restore()

        self.moving(paint, warmth_flows)

    # ---- readings beside it ---------------------------------------------------------

    def _readings(self):
        now, facts = self.values or {}, self.facts
        if not now or not facts:
            return []
        low, high = facts["min_khz"], facts["max_khz"]
        hot, guard = facts["temp_critical"] or 100, self.now["guard"]
        limit = facts["power_limit"]
        rows = []
        if now["speed"]:
            rows.append((_("Fastest core"), labels.ghz(now["speed"]),
                         _("up to {value}").format(value=labels.ghz(high)),
                         (now["speed"] - low) / max(1, high - low), None))
        if now.get("volts"):
            rows.append((_("Core voltage"), f"{now['volts']:.3f} " + _("V"),
                         _("what the processor asks for"), now["volts"] / 1.5, None))
        if now["temperature"] is not None:
            rows.append((_("Temperature"), labels.degrees(now["temperature"]),
                         _("{value} below the guard").format(value=labels.degrees(
                             max(0, guard["limit"] - now["temperature"]))),
                         warmth(now["temperature"], hot), "heat"))
        if now["power"] is not None:
            rows.append((_("CPU power"), labels.watts(now["power"]),
                         _("of {value} allowed").format(value=labels.watts(limit)) if limit
                         else _("whole processor package"),
                         now["power"] / facts["power_scale"], None))
        return rows

    def _words(self, paint, x, y, width):
        chip = self.facts["chip"]
        _w, tall = paint.text(self.facts["model"], x, y, 17, paint.ink, 600, 0, width)
        words = [chip["codename"], labels.process(chip["process"]),
                 str(chip["year"] or "")]
        y += tall + 2
        paint.text(", ".join(filter(None, words)) or self.facts["vendor"], x, y, 10.5,
                   paint.dim, 400, 0, width)
        y += 44
        for title, value, note, part, kind in self._readings():
            paint.text(title, x, y, 10, paint.dim, 400, 0, width * 0.5)
            paint.text(value, x + width, y - 6, 16, paint.ink, 400, 1)
            paint.fill(rounded(x, y + 27, width, 6, 3), paint.faint)
            filled = max(6, width * max(0, min(1, part)))
            bar = rounded(x, y + 27, filled, 6, 3)
            if kind == "heat":
                paint.fill_gradient(bar, box(x, y + 27, width, 6), (x, y), (x + width, y),
                                    heat_stops(low=0.2))
            else:
                paint.fill(bar, paint.accent)
            paint.text(note, x, y + 38, 9, paint.dim, 400, 0, width)
            y += 78
