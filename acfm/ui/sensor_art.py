"""Pictures of all sensors: the computer with its parts, and a lane for each reading."""
import math
from gettext import gettext as _

from gi.repository import Gdk, Gsk, Gtk

from . import labels
from .art import (Canvas, Living, arc, box, fade, heat, heat_stops, mix, picture, point, put,
                  rgba, rounded)
from .scenes import PowerFlow, draw_fan, fan_pace

WHITE, GOLD = rgba("#ffffff"), rgba("#c9a558")
DARK, CHIP = rgba("#16181d"), rgba("#2a2e37")
GOOD, BAD = rgba("#2ec27e"), rgba("#e5484d")
# Parts of the computer, in the order in which they stand around the processor.
PARTS = ("cpu", "fan", "disk", "board", "net", "gpu", "memory", "power")
CHIPS = {"cpu": ("coretemp", "k10temp", "zenpower", "fam15h"),
         "disk": ("nvme", "drivetemp"),
         "net": ("iwlwifi", "mt7", "ath", "rtw", "r8169"),
         "gpu": ("amdgpu", "nouveau", "i915", "xe", "radeon"),
         "memory": ("spd5118", "jc42"),
         "power": ("BAT", "AC", "ucsi")}
SUPPLIES = {"12v": 12, "5v": 5, "3v3": 3.3, "standby": 3.3, "standby5": 5}


WHOLE = ("Package id 0", "Tctl", "Tdie", "Composite")


def part_of(sensor):
    """Which part of the computer a sensor belongs to. Each disk is one of its own."""
    if sensor.get("disk"):
        return "disk:" + sensor["disk"]
    found = next((part for part, chips in CHIPS.items()
                  if sensor["chip"].startswith(chips)), "board")
    if found == "board" and sensor["kind"] == "temp" and (
            sensor["label"] == "CPU" or sensor["meaning"] == "cpu"):
        return "cpu"  # The firmware measures it, too.
    return "fan" if sensor["kind"].startswith("fan") and found != "gpu" else found


def part_name(part, disks=(), rows=()):
    if part.startswith("disk:"):
        kind = next((d["kind"] for d in disks if "disk:" + d["name"] == part), "")
        return {"nvme": _("NVMe drive"), "ssd": _("SSD drive"),
                "hdd": _("Hard disk")}.get(kind, _("Disk"))
    chips = {labels.sensor_chip(row["chip"]) for row in rows}
    if part in ("net", "power") and len(chips) == 1:
        return chips.pop()  # Wi-Fi, or only the battery
    return {"cpu": _("Processor"), "fan": _("Fan"), "disk": _("Disk"), "board": _("Board"),
            "net": _("Network"), "gpu": _("Graphics"), "memory": _("Memory"),
            "power": _("Mains and battery")}[part]


def size_text(count):
    """As it stands on the disk: in powers of ten."""
    giga = count / 1e9
    return f"{giga / 1000:.3g} " + _("TB") if giga >= 1000 else f"{giga:.0f} " + _("GB")


def about_disk(part, disks):
    """'512 GB, name of the model', or ''."""
    return next((", ".join(t for t in (size_text(d["bytes"]), d["model"]) if t)
                 for d in disks if "disk:" + d["name"] == part), "")


def split_parts(sensors, disks=()):
    """{part: [sensors]}, in a fixed order. A disk is there also without a sensor."""
    found = {"disk:" + disk["name"]: [] for disk in disks}
    for sensor in sensors:
        found.setdefault(part_of(sensor), []).append(sensor)
    for part, rows in found.items():
        if not rows:
            rows.append({"chip": "", "kind": "none", "value": 0, "critical": None,
                         "label": "", "meaning": "", "id": part,
                         "title": _("Temperature"), "words": ""})
    order = lambda part: (PARTS.index(part.partition(":")[0]), part)
    return {part: found[part] for part in sorted(found, key=order)}


def main_first(sensors):
    """What a part shows in large: its hottest place, its fan, or else its first number."""
    part = part_of(sensors[0])
    order = {"temp": 0, "fan": 1} if part == "gpu" else {
        "fan": 0, "fan_percent": 0, "temp": 1}
    return sorted(sensors, key=lambda s: (
        s["label"] not in WHOLE, order.get(s["kind"], 2),
        -s["value"] if s["kind"] in order else 0))


def warm(sensor):
    """0 is cool, 1 is the temperature where this part gets into trouble."""
    return max(0.0, min(1.0, (sensor["value"] - 25) / ((sensor["critical"] or 95) - 25)))


def along(points, share):
    """The place on a line of several pieces after this share of its length."""
    pieces = [(a, b, math.dist(a, b)) for a, b in zip(points, points[1:])]
    left = share * sum(length for _a, _b, length in pieces)
    for (x0, y0), (x1, y1), length in pieces:
        if left <= length and length:
            part = left / length
            return x0 + (x1 - x0) * part, y0 + (y1 - y0) * part
        left -= length
    return points[-1]


class ComputerMap(Living):
    """The parts around the processor. Light runs to it from each of them, faster
    and warmer the hotter that part is. Press a part to see only its sensors."""

    __gtype_name__ = "AcfmComputerMap"
    ROW, CORE = 100, 118
    WIDE = 760  # From here on the parts stand on both sides of the processor.

    def __init__(self, chosen=None):
        super().__init__(height=340, min_width=300)
        self.parts, self.part, self.places, self.disks = {}, None, {}, ()
        self.laptop, self.on_ac, self.rotors, self.charge = False, True, [], 100
        self.chosen = chosen or (lambda _part: None)
        press = Gtk.GestureClick()
        press.connect("released", self._on_press)
        self.add_controller(press)
        move = Gtk.EventControllerMotion()
        move.connect("motion", self._on_move)
        self.add_controller(move)

    def _at(self, x, y):
        return next((part for part, (left, top, width, height) in self.places.items()
                     if left <= x <= left + width and top <= y <= top + height), None)

    def _on_press(self, _gesture, _count, x, y):
        part = self._at(x, y)
        self.choose(None if part == self.part else part)

    def _on_move(self, _controller, x, y):
        self.set_cursor(Gdk.Cursor.new_from_name("pointer") if self._at(x, y) else None)

    def choose(self, part):
        self.part = part
        self.queue_draw()
        self.chosen(part)

    def height_for(self, width):
        others = max(0, len(self.parts) - ("cpu" in self.parts))
        rows = math.ceil(others / 2)
        return max(260, rows * self.ROW + 50) if width >= self.WIDE else 190 + rows * self.ROW

    def update(self, parts, on_ac=True, laptop=False, disks=(), charge=100):
        self.charge = charge
        self.disks = disks
        if list(parts) != list(self.parts):
            self.queue_resize()
            if self.part not in parts:
                self.part = None
        self.parts, self.on_ac, self.laptop = parts, on_ac, laptop
        self.show(**{part: main_first(rows)[0]["value"] for part, rows in parts.items()})
        speeds = {}
        for part, rows in parts.items():
            hot = next((s for s in main_first(rows) if s["kind"] == "temp"), None)
            speeds[part] = 0.16 + 0.5 * warm(hot) if hot else 0.24
            if part == "fan":
                main = main_first(rows)[0]
                turns = main["value"] * (45 if main["kind"] == "fan_percent" else 1)
                speeds["blades"] = fan_pace(turns, laptop)
        self.live(speeds if on_ac else {})
        self.describe(", ".join(
            f"{part_name(part, disks, rows)}: {labels.reading(rows[0]['kind'], rows[0]['value'])}"
            for part, rows in ((p, main_first(r)) for p, r in parts.items())))

    # ---- the drawing --------------------------------------------------------

    def draw(self, paint, width, height):
        if not self.parts:
            return
        self.places, self.rotors = {}, []
        others = [part for part in self.parts if part != "cpu"]
        wide = width >= self.WIDE
        self._plate(paint, width, height)
        cx, cy = width / 2, height / 2 if wide else 100
        size, block = self.CORE, min(290, (width - self.CORE) / 2 - 96) if wide else width / 2 - 36
        tracks = []
        for index, part in enumerate(others):
            right, row = index % 2, index // 2
            count = (len(others) + (1 - right)) // 2
            y = (height / 2 + (row - (count - 1) / 2) * self.ROW if wide
                 else 190 + (row + 0.5) * self.ROW - 8)
            edge = 26 if wide else 14
            left = width - edge - block if right else edge
            self.places[part] = (left, y - 42, block, 84)
            inner = left - 6 if right else left + block + 6
            if wide:
                side = 1 if right else -1
                port = cy + (row - (count - 1) / 2) * 24
                x1 = cx + side * (size / 2 + 12)
                # The outer ones turn last, so that no two of them cross.
                bend = x1 + side * (18 + ((count - 1) / 2 - abs(row - (count - 1) / 2)) * 16)
                slope = min(abs(inner - bend), abs(y - port) * 0.7)
                line = [(inner, y), (bend + side * slope, y), (bend, port), (x1, port)]
            else:
                line = [(inner, y), (cx + (9 if right else -9), y),
                        (cx + (9 if right else -9), cy + size / 2 + 12)]
            tracks.append((part, line, self._tone(paint, part)))
        for part, line, tone in tracks:
            self._track(paint, line, tone)
        sparks = [(part, line, self._spark(paint, tone)) for part, line, tone in tracks]
        self.moving(paint, lambda p: self._run(p, sparks))
        self._core(paint, cx, cy, size)
        if "cpu" in self.parts:
            self.places["cpu"] = (cx - size / 2 - 8, cy - size / 2 - 8, size + 16, size + 16)
        for part in others:
            self._block(paint, part, *self.places[part])
        self.moving(paint, self._turn)

    def _tone(self, paint, part):
        if self.parts[part][0]["kind"] == "none":
            return rgba("#77818e")
        hot = next((s for s in main_first(self.parts[part]) if s["kind"] == "temp"), None)
        return heat(0.18 + 0.72 * warm(hot)) if hot else paint.accent

    @staticmethod
    def _plate(paint, width, height):
        """The board on which everything stands."""
        plate = rounded(4, 4, width - 8, height - 8, 22)
        tint = mix(paint.accent, rgba("#0d1512") if paint.dark else rgba("#eef4f1"), 0.86)
        paint.fill(plate, tint)
        paint.to.push_fill(plate, Gsk.FillRule.WINDING)
        for index in range(int(width // 46) + 1):  # Conductors that lead nowhere here
            x = 20 + index * 46
            low = 18 + (index * 37) % 40
            color = fade(paint.ink, 0.045)
            paint.line(x, 4, x, low, color, 2)
            paint.dot(x, low, 3, color)
            paint.line(x + 20, height - 4, x + 20, height - low * 0.8, color, 2)
            paint.dot(x + 20, height - low * 0.8, 3, color)
        paint.to.pop()
        paint.stroke(plate, 1, fade(paint.ink, 0.12))
        for x in (20, width - 20):
            for y in (20, height - 20):
                paint.stroke(arc(x, y, 5, 0, 1), 2, fade(GOLD, 0.55))

    @staticmethod
    def _track(paint, line, tone):
        for offset, alpha in ((-5, 0.22), (0, 0.5), (5, 0.22)):
            path = Gsk.PathBuilder.new()
            for index, (x, y) in enumerate(line):
                step = path.line_to if index else path.move_to
                # Across a vertical piece the neighbours stand beside each other.
                up = len(line) == 3 and index > 0
                step(x + (offset if up else 0), y + (0 if up and index == 2 else offset))
            paint.stroke(path.to_path(), 2, fade(tone, alpha))
        paint.dot(*line[0], 4, tone)

    def _spark(self, _paint, tone):
        def draw(paint):
            paint.glow(0, 0, 13, 13, fade(tone, 0.9))
            paint.dot(0, 0, 2.6, WHITE)
        return picture(draw, self)

    def _run(self, paint, sparks):
        for index, (part, line, spark) in enumerate(sparks):
            for more in range(3):
                share = (self.way(part) + more / 3 + index * 0.13) % 1
                alpha = min(1, share * 8, (1 - share) * 8)
                put(paint.to, spark, *along(line, share), alpha)

    def _turn(self, paint):
        for _name, x, y, blades in self.rotors:
            paint.to.save()
            paint.to.translate(point(x, y))
            paint.to.rotate(self.way("blades") * 360 % 360)
            paint.to.append_node(blades)
            paint.to.restore()

    def _core(self, paint, cx, cy, size):
        rows = self.parts.get("cpu")
        main = main_first(rows)[0] if rows else None
        tone = self._tone(paint, "cpu") if rows else fade(paint.ink, 0.3)
        x, y = cx - size / 2, cy - size / 2
        paint.glow(cx, cy, size * 1.15, size * 1.05, fade(tone, 0.5))
        for index in range(11):
            at = size * (0.1 + 0.08 * index)
            for px, py, pw, ph in ((at - 2, -8, 4, 10), (at - 2, size - 2, 4, 10),
                                   (-8, at - 2, 10, 4), (size - 2, at - 2, 10, 4)):
                paint.fill(rounded(x + px, y + py, pw, ph, 1.5), GOLD)
        body = rounded(x, y, size, size, 14)
        paint.fill_gradient(body, box(x, y, size, size), (x, y), (x + size, y + size),
                            [(0, CHIP), (1, DARK)])
        paint.stroke(body, 2.5 if self.part == "cpu" else 1,
                     paint.accent if self.part == "cpu" else fade(WHITE, 0.16))
        inner = size * 0.7
        left, top = cx - inner / 2, cy - inner / 2
        paint.fill_gradient(rounded(left, top, inner, inner, 8), box(left, top, inner, inner),
                            (left, top), (left + inner, top + inner),
                            [(0, mix(tone, WHITE, 0.12)), (1, mix(tone, DARK, 0.45))])
        if main:
            paint.text(labels.reading(main["kind"], self.values.get("cpu", main["value"])),
                       cx, cy - 23, 17, WHITE, 600, 0.5)
            paint.text(_("Processor"), cx, cy + 7, 8.5, fade(WHITE, 0.85), 500, 0.5,
                       inner - 6)

    def _block(self, paint, part, left, top, width, height):
        rows = main_first(self.parts[part])
        tone, on = self._tone(paint, part), part == self.part
        card = rounded(left, top, width, height, 14)
        paint.fill(card, fade(paint.accent if on else paint.ink, 0.18 if on else 0.07))
        paint.stroke(card, 2 if on else 1, paint.accent if on else fade(paint.ink, 0.12))
        cx, cy = left + 52, top + height / 2
        if rows[0]["kind"] == "temp":
            paint.glow(cx, cy, 50, 42, fade(tone, 0.34))
        kind = next((d["kind"] for d in self.disks if "disk:" + d["name"] == part),
                    "nvme" if part.startswith("disk") else part)
        getattr(self, f"_{kind}", self._board)(paint, cx, cy, tone)
        small = width < 250
        x = left + (98 if small else 104)
        room = left + width - x - 6
        more = about_disk(part, self.disks) or ", ".join(
            labels.reading(s["kind"], s["value"]) for s in rows[1:3] if not s.get("doubtful"))
        top += 0 if more else 11
        value = labels.reading(rows[0]["kind"], self.values.get(part, rows[0]["value"]))
        silent = rows[0]["kind"] == "none"
        paint.text(part_name(part, self.disks, rows), x, top + 9, 9.5, paint.dim, 500, 0, room)
        paint.text(value, x, top + (26 if small else 24), 
                   11 if silent else 12 if small else 15, paint.dim if silent else paint.ink,
                   500 if silent else 600, 0, room)
        if more:
            paint.text(more, x, top + 54, 9, paint.dim, 400, 0, room)

    # ---- the parts ------------------------------------------------------------

    def _fan(self, paint, cx, cy, _tone):
        turning = main_first(self.parts["fan"])[0]["value"] > 0
        draw_fan(self, paint, "blades", cx, cy, 66,
                 paint.accent if turning else fade(paint.ink, 0.35), self.laptop)

    @staticmethod
    def _stick(paint, cx, cy, width, height, tone, chips):
        x, y = cx - width / 2, cy - height / 2
        for index in range(int((width - 10) // 6)):
            paint.fill(rounded(x + 6 + index * 6, y + height - 3, 3.5, 8, 1), GOLD)
        body = rounded(x, y, width, height, 4)
        paint.fill_gradient(body, box(x, y, width, height), (x, y), (x, y + height),
                            [(0, mix(tone, DARK, 0.55)), (1, mix(tone, DARK, 0.78))])
        paint.stroke(body, 1, fade(WHITE, 0.2))
        step = (width - 8) / chips
        for index in range(chips):
            paint.fill(rounded(x + 6 + index * step, y + 7, step - 4, height - 15, 2), DARK)
            paint.fill(rounded(x + 9 + index * step, y + 10, step * 0.35, 2, 1),
                       fade(WHITE, 0.3))

    @staticmethod
    def _nvme(paint, cx, cy, tone):
        """A flat M.2 stick: contacts at one end, a screw at the other."""
        x, y, width, height = cx - 41, cy - 15, 82, 30
        for index in range(8):  # With the gap that fits into the slot
            if index != 5:
                paint.fill(rounded(x - 5, y + 2.5 + index * 3.3, 8, 2.2, 0.6), GOLD)
        body = rounded(x, y, width, height, 3)
        paint.fill_gradient(body, box(x, y, width, height), (x, y), (x, y + height),
                            [(0, rgba("#1d5a45")), (1, rgba("#123a2d"))])
        paint.stroke(body, 1, fade(WHITE, 0.22))
        for left, wide in ((7, 13), (24, 21), (49, 21)):
            paint.fill(rounded(x + left, y + 5, wide, height - 10, 2), DARK)
        paint.fill(rounded(x + 24, y + 5, 46, height - 10, 2), mix(tone, DARK, 0.62))
        paint.text("NVMe", x + 47, cy - 7 * paint.text_scale, 7.5, WHITE, 700, 0.5)
        paint.dot(x + width, cy, 5, GOLD)
        paint.dot(x + width, cy, 2.4, DARK)

    @staticmethod
    def _case(paint, x, y, width, height, top, low):
        """A closed drive with screws and the two plugs of SATA below."""
        for left, wide in ((0.16, 0.42), (0.64, 0.22)):
            paint.fill(rounded(x + left * width, y + height - 2, wide * width, 7, 1.5), DARK)
            for index in range(int(wide * width // 4)):
                paint.fill(rounded(x + left * width + 2 + index * 4, y + height + 1, 2, 4, 0.5),
                           GOLD)
        body = rounded(x, y, width, height, 6)
        paint.fill_gradient(body, box(x, y, width, height), (x, y), (x + width, y + height),
                            [(0, top), (1, low)])
        paint.stroke(body, 1, fade(WHITE, 0.25))
        for dx in (5, width - 5):
            for dy in (5, height - 5):
                paint.dot(x + dx, y + dy, 1.8, fade(WHITE, 0.45))

    def _ssd(self, paint, cx, cy, tone):
        x, y = cx - 27, cy - 34
        self._case(paint, x, y, 54, 63, rgba("#4b505c"), rgba("#23262e"))
        paint.fill(rounded(x + 7, y + 14, 40, 34, 3), mix(tone, DARK, 0.5))
        paint.fill(rounded(x + 7, y + 42, 40, 6, 1.5), tone)
        paint.text("SSD", cx, y + 27 - 9 * paint.text_scale, 9.5, WHITE, 800, 0.5)

    def _hdd(self, paint, cx, cy, tone):
        """Open, with its disk and the arm that reads it."""
        x, y = cx - 28, cy - 35
        self._case(paint, x, y, 56, 65, rgba("#9aa0aa"), rgba("#5b606b"))
        px, py = cx, y + 27
        paint.dot(px, py, 23, rgba("#3a3e47"))
        paint.fill_gradient(rounded(px - 21, py - 21, 42, 42, 21), box(px - 21, py - 21, 42, 42),
                            (px - 21, py - 21), (px + 21, py + 21),
                            [(0, rgba("#f2f4f7")), (0.45, rgba("#a8aeb9")),
                             (0.55, rgba("#dfe3e9")), (1, rgba("#7d838f"))])
        for radius in (9, 13, 17):
            paint.stroke(arc(px, py, radius, 0, 1), 0.7, fade(DARK, 0.25))
        paint.dot(px, py, 5.5, rgba("#4a4e58"))
        paint.dot(px, py, 2.2, tone)
        paint.line(x + 47, y + 55, px + 6, py + 9, rgba("#2b2e36"), 4)
        paint.line(px + 6, py + 9, px + 2, py + 11, tone, 3)
        paint.dot(x + 47, y + 55, 5.5, rgba("#2b2e36"))
        paint.dot(x + 47, y + 55, 2, fade(WHITE, 0.6))

    def _memory(self, paint, cx, cy, tone):
        self._stick(paint, cx, cy - 11, 78, 25, tone, 6)
        self._stick(paint, cx, cy + 19, 78, 25, tone, 6)

    def _net(self, paint, cx, cy, tone):
        for radius in (14, 23, 32):
            paint.stroke(arc(cx, cy + 16, radius, -0.125, 0.125), 4.5,
                         fade(tone, 1.1 - radius / 50))
        paint.dot(cx, cy + 15, 5, tone)

    def _gpu(self, paint, cx, cy, tone):
        x, y = cx - 41, cy - 22
        paint.fill(rounded(x + 10, y + 42, 46, 8, 1), GOLD)
        body = rounded(x, y, 82, 44, 6)
        paint.fill_gradient(body, box(x, y, 82, 44), (x, y), (x + 82, y + 44),
                            [(0, mix(tone, DARK, 0.5)), (1, DARK)])
        paint.stroke(body, 1, fade(WHITE, 0.2))
        for fx in (cx - 19, cx + 19):
            paint.dot(fx, cy, 16, fade(WHITE, 0.10))
            for blade in range(7):
                a = blade * math.tau / 7
                paint.line(fx, cy, fx + 13 * math.cos(a), cy + 13 * math.sin(a),
                           fade(WHITE, 0.45), 2.5)
            paint.dot(fx, cy, 4, tone)

    def _power(self, paint, cx, cy, _tone):
        if all(row["chip"].startswith("BAT") for row in self.parts["power"]):
            PowerFlow._battery(paint, cx, cy + 2, 32, 54, self.charge / 100)
            return
        paint.dot(cx, cy, 30, fade(paint.accent, 0.2))
        paint.icon("acfm-plug-symbolic", cx, cy, 28, paint.accent)

    @staticmethod
    def _board(paint, cx, cy, tone):
        """The small chip that measures, between its neighbours."""
        for index in range(6):
            at = -20 + index * 8
            paint.line(cx - 32, cy + at, cx + 32, cy + at, GOLD, 2.5)
        body = rounded(cx - 25, cy - 27, 50, 54, 5)
        paint.fill_gradient(body, box(cx - 25, cy - 27, 50, 54), (cx, cy - 27), (cx, cy + 27),
                            [(0, CHIP), (1, DARK)])
        paint.stroke(body, 1, fade(WHITE, 0.2))
        paint.stroke(rounded(cx - 4, cy - 14, 8, 20, 4), 1.6, fade(WHITE, 0.8))
        paint.dot(cx, cy + 8, 7, tone)
        paint.line(cx, cy - 4, cx, cy + 8, tone, 3)


class SensorLanes(Canvas):
    """Each reading on a scale of its own, with the lowest and highest so far."""

    __gtype_name__ = "AcfmSensorLanes"
    LANE, HEAD, GAP = 50, 46, 16

    def __init__(self):
        super().__init__(height=200, min_width=280)
        self.groups, self.seen, self.disks = [], {}, ()

    def update(self, parts, disks=()):
        """`parts` is {part: [sensors]}; each sensor knows its `id`, `title`, `words`."""
        self.disks = disks
        shape = [(part, [s["id"] for s in rows]) for part, rows in parts.items()]
        if shape != [(part, [s["id"] for s in rows]) for part, rows in self.groups]:
            self.queue_resize()
        self.groups = list(parts.items())
        for _part, rows in self.groups:
            for sensor in rows:
                low, high = self.seen.get(sensor["id"], (sensor["value"],) * 2)
                self.seen[sensor["id"]] = (min(low, sensor["value"]), max(high, sensor["value"]))
        self.show(**{s["id"]: s["value"] for _part, rows in self.groups for s in rows})
        self.describe(", ".join(f"{s['title']}: {labels.reading(s['kind'], s['value'])}"
                                for _part, rows in self.groups for s in rows))

    def _tall(self, rows):
        return self.HEAD + len(rows) * self.LANE + 8

    def _places(self, width):
        """[(part, rows, left, top, width)], the next one always in the shorter column."""
        count = 2 if width >= 700 and len(self.groups) > 1 else 1
        wide, filled, found = (width - 22 * (count - 1)) / count, [0] * count, []
        for part, rows in self.groups:
            side = filled.index(min(filled))
            found.append((part, rows, side * (wide + 22), filled[side], wide))
            filled[side] += self._tall(rows) + self.GAP
        return found, max(filled) - self.GAP if self.groups else 0

    def height_for(self, width):
        return int(max(60, self._places(width)[1]))

    def draw(self, paint, width, height):
        for part, rows, left, top, wide in self._places(width)[0]:
            card = rounded(left, top, wide, self._tall(rows), 14)
            paint.fill(card, fade(paint.ink, 0.06))
            used, _h = paint.text(part_name(part, self.disks, rows), left + 18, top + 13, 11.5,
                                  paint.ink, 700)
            chips = about_disk(part, self.disks) or ", ".join(dict.fromkeys(s["chip"] for s in rows if s["chip"] != "controller"))
            paint.text(chips, left + wide - 18, top + 15, 8.5, paint.dim, 400, 1,
                       wide - used - 50)
            for index, sensor in enumerate(rows):
                self._lane(paint, sensor, left + 18, top + self.HEAD + index * self.LANE,
                           wide - 36)

    @staticmethod
    def _end(sensor, high):
        """Where a scale ends that has no natural end."""
        if sensor["kind"] == "fan_percent":
            return 100
        if sensor["kind"] == "fan":
            made_for = sensor.get("highest") or next(
                (n for n in (2000, 3000, 5000, 7000) if high <= n), high)
            return max(high, made_for)
        steps = {"power": (5, 15, 30, 65, 120, 250, 500)}.get(
            sensor["kind"], (1.5, 2, 3.5, 6, 13.5))
        return next((n for n in steps if high <= n), high * 1.1)

    def _lane(self, paint, sensor, left, top, width):
        kind, now = sensor["kind"], self.values.get(sensor["id"], sensor["value"])
        low, high = self.seen[sensor["id"]]
        used, _h = paint.text(labels.reading(kind, now), left + width, top, 10.5, paint.ink,
                              600, 1)
        room = width - used - 14
        named, _h = paint.text(sensor["title"], left, top, 10.5, paint.ink, 400, 0, room)
        if sensor["words"] and room - named > 70:
            paint.text(sensor["words"], left + named + 10, top + 2, 8.5, paint.dim, 400, 0,
                       room - named - 10)
        if kind == "none":
            return
        y, thick = top + 29, 7
        area = box(left, y - thick, width, 2 * thick)
        bar = lambda x0, x1, tall=thick: rounded(
            left + x0 * width, y - tall / 2, max(tall, (x1 - x0) * width), tall, tall / 2)
        supply = SUPPLIES.get(sensor["meaning"]) if kind == "in" else None
        if supply:
            place = lambda value: max(0.0, min(1.0, (value / supply - 0.9) / 0.2))
            paint.fill(bar(0, 1), fade(paint.ink, 0.10))
            paint.fill(bar(0.25, 0.75), fade(GOOD, 0.28))  # Within 5 %
            at = place(now)
            color = GOOD if 0.25 <= at <= 0.75 else BAD
            paint.glow(left + at * width, y, 16, 14, fade(color, 0.6))
            paint.dot(left + at * width, y, 5.5, color)
            return
        if kind == "temp":
            first, last = 15, max(sensor["critical"] or 100, 60)
            place = lambda value: max(0.0, min(1.0, (value - first) / (last - first)))
            line = (left, 0), (left + width, 0)
            paint.fill_gradient(bar(0, 1), area, *line, heat_stops(alpha=0.20))
            paint.fill_gradient(bar(0, place(now)), area, *line, heat_stops())
            tone = heat(0.12 + 0.8 * place(now))
        else:
            top_value = self._end(sensor, high)
            place = lambda value: max(0.0, min(1.0, value / top_value))
            paint.fill(bar(0, 1), fade(paint.ink, 0.10))
            paint.fill(bar(0, place(now)), fade(paint.accent, 0.9))
            tone = paint.accent
        if high > low and place(high) - place(low) > 0.004:
            paint.fill(bar(place(low), place(high), 13), fade(paint.ink, 0.20))
        paint.glow(left + place(now) * width, y, 15, 13, fade(tone, 0.7))
        paint.dot(left + place(now) * width, y, 4.5, WHITE)
