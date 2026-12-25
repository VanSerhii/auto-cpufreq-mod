"""The battery: how it looks inside, how long it lasts, how much it has aged."""
import math
import time
from gettext import gettext as _

from gi.repository import Adw, Gsk, Gtk, Pango

from . import labels, upower
from .art import Canvas, Living, box, fade, mix, picture, put, rgba, rounded

WHITE = rgba("#ffffff")
SHELL = (rgba("#343743"), rgba("#1c1d26"))
FOIL = (rgba("#565b6b"), rgba("#3a3e4b"), rgba("#4c5160"))
BOARD = (rgba("#1f7a55"), rgba("#14523a"))
GOLD = rgba("#e9b949")
WIRES = tuple(map(rgba, ("#e5484d", "#f2f2f2", "#f5c542", "#4aa3ff", "#202024")))
LEVELS = ((0.0, "#e5484d"), (0.15, "#ee6a35"), (0.32, "#f0b429"), (0.55, "#3fc380"),
          (1.0, "#2ec27e"))
DAY, WEEK, ASK_SECONDS = 86400, 7 * 86400, 120


def level_color(level):
    """Red, amber, green: the colours that a battery has everywhere."""
    level = max(0.0, min(1.0, level))
    for (low, first), (high, second) in zip(LEVELS, LEVELS[1:]):
        if level <= high:
            return mix(rgba(first), rgba(second), (level - low) / (high - low))
    return rgba(LEVELS[-1][1])


def clock(seconds):
    return time.strftime("%H:%M", time.localtime(seconds))


class BatteryPack(Living):
    """The open battery with its cells, and beside it the charge and the times."""

    __gtype_name__ = "AcfmBatteryPack"

    def __init__(self):
        super().__init__(height=330, min_width=300)
        self.battery, self.cards = None, []

    def height_for(self, width):
        return 330 if width >= 700 else 330 + 60 + 78 * max(1, len(self.cards))

    def update(self, battery, built_in, cards):
        count = len(self.cards)
        self.battery, self.cards, self.built_in = battery, cards, built_in
        if count != len(cards):
            self.queue_resize()
        stop = battery["charge_stop"] or 100
        self.show(level=(battery["percent"] or 0) / 100, stop=float(stop))
        self.describe(", ".join([
            f"{_('Battery')}: {labels.percent(battery['percent'])}",
            labels.battery_status(battery["status"]),
            *(f"{title}: {value}" for title, value, _note in cards)]))
        status = battery["status"]
        self.live({"energy": 0.45 * ((status == "Discharging") - (status == "Charging")),
                   "wave": 0.58 * (status == "Charging"),
                   "bubbles": 0.36 * (status == "Charging")})

    # ---- picture ---------------------------------------------------------

    def draw(self, paint, width, height):
        if not self.battery or not self.values:
            return
        if width >= 700:
            pack = min(660, width * 0.60)
            self._pack(paint, 14, 40, pack - 14, 262)
            self._words(paint, pack + 44, 34, width - pack - 58)
        else:
            self._pack(paint, 14, 40, width - 28, 250)
            self._words(paint, 24, 318, width - 48)

    def _words(self, paint, x, y, width):
        level = self.values["level"]
        big, _h = paint.text(labels.percent(100 * level), x, y - 12, 38, paint.ink, 200)
        watts = self.battery["watts"]
        paint.text(labels.battery_status(self.battery["status"]), x + big + 16, y + 6, 11,
                   paint.ink, 600, 0, width - big - 16)
        if watts:
            paint.text(labels.watts(watts), x + big + 16, y + 25, 10.5, paint.dim)
        y += 78
        for title, value, note in self.cards:
            paint.fill(rounded(x, y, 4, 58, 2), level_color(level))
            paint.text(title, x + 18, y - 3, 10, paint.dim, 400, 0, width - 18)
            paint.text(value, x + 18, y + 13, 18, paint.ink, 400, 0, width - 18)
            paint.text(note, x + 18, y + 43, 9.5, paint.dim, 400, 0, width - 18)
            y += 78

    def _pack(self, paint, x, y, width, height):
        battery, level = self.battery, self.values["level"]
        color = level_color(level)
        paint.glow(x + width / 2, y + height / 2, width * 0.62, height * 0.85,
                   fade(color, 0.22))
        if self.built_in:
            self._plug(paint, x, y, width)
        else:
            self._contacts(paint, x, y, width, height)
        radius = 20 if self.built_in else 12
        shell = rounded(x, y, width, height, radius)
        paint.fill_gradient(shell, box(x, y, width, height), (x, y), (x, y + height),
                            [(0, SHELL[0]), (1, SHELL[1])])
        paint.stroke(shell, 1.5, fade(WHITE, 0.16) if paint.dark else fade(SHELL[1], 0.8))
        self._board(paint, x + 14, y + 12, width - 28, 24, color)

        series = min(battery["cells"] or 1, 12)
        beside = min(battery["beside"], 4 if series <= 4 else 2)
        gap = 14 if series <= 4 else 8
        area, top = width - 28, y + 54
        step = (area + gap) / series
        tall = height - 54 - 16
        for index in range(series):
            left = x + 14 + index * step
            self._tabs(paint, left, y + 36, step - gap, 18)
            if battery["cells"] and not self._flat():
                part = (step - gap + 4) / beside
                for number in range(beside):
                    self._cell(paint, left + number * part, top + 6, part - 4, tall - 6,
                               level, color, False, index)
            else:
                self._cell(paint, left, top, step - gap, tall, level, color, True, index)
            if battery["cell_volts"] and step - gap > 50:
                text = f"{battery['cell_volts']:.2f} " + _("V")
                middle = left + (step - gap) / 2
                paint.fill(rounded(middle - 31, y + height - 46, 62, 21, 10),
                           fade(SHELL[1], 0.72))
                paint.text(text, middle, y + height - 45, 9.5, WHITE, 600, 0.5)
        if self.values["stop"] < 99.5:
            line = top + 8 + (tall - 16) * (1 - self.values["stop"] / 100)
            paint.line(x + 14, line, x + width - 14, line, fade(WHITE, 0.85), 1.6, [5, 5])
            paint.text(_("stops at {value}").format(
                value=labels.percent(self.values["stop"])), x + width - 22,
                line - 19 if line > top + 26 else line + 4, 9.5, WHITE, 600, 1)

    def _flat(self):
        kind = (self.battery["chemistry"] or "").lower()
        design, count = self.battery["volts_design"], self.battery["cells"]
        if "poly" in kind or kind == "lip":
            return True
        if "ni" in kind:
            return False
        if design and count and 3.55 <= design / count <= 3.95:
            return design / count >= 3.75
        return self.built_in

    @staticmethod
    def _plug(paint, x, y, width):
        """The cable of a built-in battery that goes to the main board."""
        right = x + width - 46
        for index, color in enumerate(WIRES):
            wire = Gsk.PathBuilder.new()
            at = right - index * 6
            wire.move_to(at, y + 14)
            wire.cubic_to(at, y - 14, at - 26, y - 4, at - 26, y - 20)
            paint.stroke(wire.to_path(), 3, fade(color, 0.92))
        paint.fill(rounded(right - 58, y - 34, 40, 16, 4), rgba("#e8e6df"))
        paint.stroke(rounded(right - 58, y - 34, 40, 16, 4), 1, fade(SHELL[1], 0.5))
        for index in range(5):
            paint.fill(rounded(right - 53 + index * 6.4, y - 30, 3, 8, 1), GOLD)

    @staticmethod
    def _contacts(paint, x, y, width, height):
        """The connector and the latches of a battery that can be taken out."""
        middle = x + width / 2
        paint.fill(rounded(middle - 62, y - 18, 124, 30, 6), SHELL[1])
        for index in range(7):
            paint.fill(rounded(middle - 51 + index * 15.2, y - 13, 9, 11, 2), GOLD)
        for side in (x + 26, x + width - 70):
            paint.fill(rounded(side, y + height - 6, 44, 15, 5), SHELL[0])
            for index in range(5):
                paint.line(side + 10 + index * 6, y + height + 2, side + 10 + index * 6,
                           y + height + 6, fade(WHITE, 0.35), 1.4)

    def _board(self, paint, x, y, width, height, color):
        """The electronics that watch the cells. Energy runs through it."""
        board = rounded(x, y, width, height, 5)
        paint.fill_gradient(board, box(x, y, width, height), (x, y), (x, y + height),
                            [(0, BOARD[0]), (1, BOARD[1])])
        middle = y + height / 2
        paint.line(x + 10, middle, x + width - 10, middle, fade(GOLD, 0.45), 1.4)
        for part, size in ((0.16, 26), (0.38, 15), (0.60, 34), (0.86, 13)):
            left = x + width * part
            paint.fill(rounded(left, y + 5, size, height - 10, 2), rgba("#15161c"))
            paint.dot(left + 4, y + 8.5, 1, fade(WHITE, 0.5))
        status = self.battery["status"]
        if status not in ("Charging", "Discharging"):
            return
        count = max(3, int(width / 110))

        def spark(small):
            small.glow(0, 0, 20, 11, fade(WHITE, 0.55))
            small.dot(0, 0, 2.6, fade(WHITE, 0.95))

        light = picture(spark, self)

        def sparks(frame):  # The plug is on the right.
            for index in range(count):
                part = (self.way("energy") + index / count) % 1
                put(frame.to, light, x + 10 + (width - 20) * part, middle,
                    math.sin(math.pi * part))

        self.moving(paint, sparks)

    @staticmethod
    def _tabs(paint, x, y, width, height):
        for part, color in ((0.3, GOLD), (0.7, rgba("#c9ccd6"))):
            paint.fill(rounded(x + width * part - 6, y, 12, height + 6, 2), color)

    def _cell(self, paint, x, y, width, height, level, color, flat, number):
        radius = 10 if flat else min(12, width / 2.6)
        body = rounded(x, y, width, height, radius)
        if not flat:  # The raised pole of a round cell.
            paint.fill(rounded(x + width * 0.32, y - 6, width * 0.36, 12, 3), rgba("#c9ccd6"))
        paint.fill_gradient(body, box(x, y, width, height), (x, y), (x + width, y),
                            [(0, FOIL[1]), (0.3, FOIL[0]), (0.7, FOIL[2]), (1, FOIL[1])])
        paint.stroke(body, 1, fade(WHITE, 0.18))
        inset = 7 if width > 44 else 4
        left, wide = x + inset, width - 2 * inset
        top, tall = y + 8, height - 16
        window = rounded(left, top, wide, tall, max(3, radius - 4))
        paint.fill(window, fade(rgba("#000000"), 0.42))
        surface = top + tall * (1 - level)
        charging = self.battery["status"] == "Charging"
        rise = 2.6 if charging and 0.02 < level < 0.985 else 0
        stops = [(0, mix(color, WHITE, 0.28)), (0.25, color), (1, mix(color, SHELL[1], 0.45))]
        bubble = picture(lambda small: small.dot(0, 0, 2, fade(WHITE, 0.5)), self)

        def filling(frame):
            turn = self.way("wave")
            swing = [surface + rise * math.sin(math.tau * (i / 4 + turn) + number)
                     for i in range(7)]
            wave = Gsk.PathBuilder.new()
            wave.move_to(left, swing[0])
            for index in range(1, 7):
                at, half = left + wide * index / 6, left + wide * (index - 0.5) / 6
                wave.cubic_to(half, swing[index - 1], half, swing[index], at, swing[index])
            wave.line_to(left + wide, top + tall)
            wave.line_to(left, top + tall)
            wave.close()
            frame.to.push_fill(window, Gsk.FillRule.WINDING)
            frame.fill_gradient(
                wave.to_path(), box(left, surface - 5, wide, top + tall - surface + 5),
                (left, surface), (left, top + tall), stops)
            for index in range(4 if charging else 0):  # Energy on its way up.
                part = (self.way("bubbles") + index * 0.27 + number * 0.13) % 1
                put(frame.to, bubble, left + wide * (0.2 + 0.2 * index),
                    top + tall - (top + tall - surface) * part, math.sin(math.pi * part))
            frame.to.pop()

        if charging:
            self.moving(paint, filling)
        else:
            filling(paint)
        # Light from the left: a flat foil shines softly, a round can sharply.
        shine = [(0, fade(WHITE, 0.20)), (0.35, fade(WHITE, 0.03)), (1, fade(WHITE, 0))] \
            if flat else [(0, fade(WHITE, 0)), (0.22, fade(WHITE, 0.42)),
                          (0.42, fade(WHITE, 0.04)), (0.75, fade(rgba("#000000"), 0.06)),
                          (1, fade(rgba("#000000"), 0.42))]
        paint.fill_gradient(body, box(x, y, width, height), (x, y), (x + width, y), shine)


class BatteryChart(Canvas):
    """The charge of the last day, and where it goes from here."""

    __gtype_name__ = "AcfmBatteryChart"

    def __init__(self):
        super().__init__(height=230, min_width=300)
        self.rows, self.now, self.forecast, self.pointer = [], None, None, None
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda _c, x, _y: self._point(x))
        motion.connect("leave", lambda _c: self._point(None))
        self.add_controller(motion)

    def _point(self, x):
        self.pointer = x
        self.queue_draw()

    def update(self, rows, percent, forecast):
        """rows: (time, percent, state); forecast: (seconds, percent) or None."""
        self.rows, self.forecast = rows, forecast
        self.now = (time.time(), float(percent or 0))
        self.show(percent=self.now[1])
        self.describe(_("Charge of the last day"))

    def draw(self, paint, width, height):
        if not self.now:
            return
        now, percent = self.now
        left, right, top, bottom = 58, width - 16, 16, height - 34
        ahead = min(10 * 3600, max(2.5 * 3600, 1.25 * self.forecast[0])) \
            if self.forecast else 1800
        rows = [r for r in self.rows if now - DAY <= r[0] <= now]
        if rows:
            ahead = max(ahead, (now - rows[0][0]) / 7)
        # A battery that was seen for the first time an hour ago fills the picture too.
        span = min(DAY, max(3 * 3600, now - rows[0][0])) if rows else 3 * 3600
        x_of = lambda t: right - (now + ahead - t) * (right - left) / (span + ahead)
        y_of = lambda v: bottom - (bottom - top) * v / 100
        for value in (0, 50, 100):
            paint.line(left, y_of(value), right, y_of(value),
                       fade(paint.ink, 0.28 if value == 0 else 0.11))
            paint.text(f"{value} %" if value else "0", left - 9,
                       y_of(value) - 6.5 * paint.text_scale, 8.5, paint.dim, 400, 1)
        self._hours(paint, now, span, ahead, x_of, top, bottom, right - left)

        color = level_color(self.values["percent"] / 100)
        points = [(x_of(t), y_of(v)) for t, v, _s in rows] + [(x_of(now), y_of(percent))]
        if len(points) > 1:
            path, area = Gsk.PathBuilder.new(), Gsk.PathBuilder.new()
            path.move_to(*points[0])
            area.move_to(points[0][0], bottom)
            area.line_to(*points[0])
            for spot in points[1:]:
                path.line_to(*spot)
                area.line_to(*spot)
            area.line_to(points[-1][0], bottom)
            area.close()
            paint.fill_gradient(area.to_path(), box(left, top, right - left, bottom - top),
                                (0, top), (0, bottom),
                                [(0, fade(color, 0.42)), (1, fade(color, 0.04))])
            paint.stroke(path.to_path(), 2.4, color)
            # A band below the line: when it was charged.
            for (start, _v, state), (end, *_rest) in zip(rows, [*rows[1:], (now, 0, 0)]):
                if state == upower.CHARGING:
                    paint.to.append_color(fade(color, 0.9),
                                          box(x_of(start), bottom + 3,
                                              x_of(end) - x_of(start) + 0.6, 4))
        else:
            paint.text(_("Ubuntu has not recorded a history yet"),
                       (left + x_of(now)) / 2, (top + bottom) / 2 - 10, 10, paint.dim, 400,
                       0.5, x_of(now) - left - 20)
        x, y = x_of(now), y_of(percent)
        paint.line(x, top, x, bottom, fade(paint.ink, 0.4), 1, [2, 4])
        if self.forecast:
            seconds, goal = self.forecast
            end = min(now + seconds, now + ahead)
            part = (end - now) / seconds if seconds else 1
            x1, y1 = x_of(end), y_of(percent + (goal - percent) * part)
            paint.line(x, y, x1, y1, fade(color, 0.85), 2.4, [2, 7])
            paint.dot(x1, y1, 4, color)
            middle = min(x1 + 34, right - 24)
            high = y1 + (8 if goal > percent else -30)
            paint.fill(rounded(middle - 24, high, 48, 22, 11), color)
            paint.text(clock(now + seconds), middle, high + 1.5, 10, SHELL[1], 700, 0.5)
        paint.dot(x, y, 9, fade(color, 0.3))
        paint.dot(x, y, 4.5, color)
        if self.pointer and rows and left <= self.pointer <= x:
            when, value, _s = min(rows, key=lambda r: abs(x_of(r[0]) - self.pointer))
            at = x_of(when)
            paint.line(at, top, at, bottom, fade(paint.ink, 0.6))
            paint.dot(at, y_of(value), 4.5, paint.ink)
            paint.text(f"{clock(when)}, {labels.percent(value)}", at, top - 15, 10,
                       paint.ink, 600, 0 if at < left + 60 else 1 if at > right - 60 else 0.5)

    @staticmethod
    def _hours(paint, now, span, ahead, x_of, top, bottom, width):
        whole = span + ahead
        step = next(s for s in (1, 2, 3, 4, 6, 12) if whole / 3600 / s <= width / 74 or s == 12)
        begin = time.localtime(now - span)
        at = time.mktime((*begin[:3], 0, 0, 0, 0, 0, -1))
        while at < now + ahead:
            if at > now - span:
                x = x_of(at)
                paint.line(x, top, x, bottom, fade(paint.ink, 0.08))
                paint.text(clock(at), x, bottom + 11, 8.5, paint.dim, 400, 0.5)
            at += step * 3600


class WearBar(Canvas):
    """Full when new, full now, and what is inside at this moment."""

    __gtype_name__ = "AcfmWearBar"

    def __init__(self):
        super().__init__(height=116, min_width=300)

    def update(self, battery):
        self.show(design=battery["energy_design"], full=battery["energy_full"],
                  now=battery["energy"] or 0.0)
        self.describe(f"{_('Capacity left of the original')}: "
                      f"{labels.percent(battery['health'])}")

    def draw(self, paint, width, height):
        now = self.values
        if not now or not now["design"] or not now["full"]:
            return
        left, right, y, tall = 14, width - 14, 34, 34
        whole = max(now["design"], now["full"])
        x_of = lambda value: left + (right - left) * value / whole
        outline = rounded(left, y, right - left, tall, 10)
        paint.fill(outline, fade(paint.ink, 0.06))
        paint.to.push_fill(outline, Gsk.FillRule.WINDING)
        lost = x_of(now["full"])
        at = lost - tall
        while at < right:  # Hatched: gone for good.
            if at + tall > lost:
                start = max(at, lost)
                paint.line(start, y + tall - (start - at), at + tall, y,
                           fade(paint.ink, 0.25), 1.3)
            at += 9
        color = level_color(now["now"] / now["full"])
        paint.to.append_color(fade(color, 0.28), box(left, y, lost - left, tall))
        paint.gradient(box(left, y, x_of(now["now"]) - left, tall), (left, y), (left, y + tall),
                       [(0, mix(color, WHITE, 0.2)), (1, color)])
        paint.to.pop()
        paint.stroke(outline, 1.4, fade(paint.ink, 0.3))
        paint.line(lost, y - 5, lost, y + tall + 5, paint.ink, 2)
        paint.text(_("new: {value}").format(value=labels.energy(now["design"])), right, y - 24,
                   10, paint.dim, 400, 1)
        text = _("full now: {value}").format(value=labels.energy(now["full"]))
        paint.text(text, max(lost, left + 200), y + tall + 9, 10, paint.ink, 600, 1)
        paint.text(_("inside: {value}").format(value=labels.energy(now["now"])), left, y - 24,
                   10, paint.ink, 600)
        gone = 100 - 100 * now["full"] / now["design"]
        if gone >= 1 and right - max(lost, left + 200) > 90:
            paint.text(_("worn: {value}").format(value=labels.percent(gone)), right,
                       y + tall + 9, 10, paint.dim, 400, 1)


class BatterySection(Gtk.Box):
    """All about one battery. Hidden until there is one."""

    __gtype_name__ = "AcfmBatterySection"

    def __init__(self, page, prefs):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=18, visible=False)
        self.prefs, self.battery, self.asked = prefs, None, 0.0
        self.name, self.rows, self.usual = "", [], None
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_start=14,
                        margin_top=6)
        self.title = Gtk.Label(xalign=0, css_classes=["title-3"])
        self.note = Gtk.Label(xalign=0, wrap=True, css_classes=["dim-label"])
        words.append(self.title)
        words.append(self.note)
        self.pack, self.chart, self.wear = BatteryPack(), BatteryChart(), WearBar()
        self.wear_box = self._titled(_("Wear"), self.wear)
        for child in (words, self.pack, self._titled(
                _("The last day and the forecast"), self.chart), self.wear_box):
            self.append(child)

        self.facts = {}
        now = self._group(_("Now"), (
            ("percent", _("Charge")), ("watts", _("Power draw")), ("amps", _("Current")),
            ("volts", _("Voltage")), ("cell_volts", _("Voltage of one cell")),
            ("temperature", _("Temperature")), ("to_full", _("Until full")),
            ("to_empty", _("Until empty")), ("whole_charge", _("From empty to full")),
            ("whole_run", _("A full battery lasts")), ("usual", _("Usual power draw"))))
        about = self._group(_("About the battery"), (
            ("place", _("Kind")), ("cells", _("Cells")), ("chemistry", _("Chemistry")),
            ("health", _("Capacity left of the original")), ("full", _("Capacity now")),
            ("design", _("Capacity when new")), ("volts_design", _("Voltage by design")),
            ("cycles", _("Charge cycles")), ("made", _("Made")), ("maker", _("Maker")),
            ("model", _("Model")), ("serial", _("Serial number")),
            ("charge_stop", _("Charging stops at"))))
        looks = ("auto", "built-in", "removable")
        self.look = Adw.ComboRow(
            title=_("Picture"), subtitle=_("If the program has guessed wrong"),
            model=Gtk.StringList.new([_("Automatic"), _("Built-in"), _("Removable")]))
        self.look.set_selected(looks.index(prefs["battery_look"])
                               if prefs["battery_look"] in looks else 0)
        self.look.connect("notify::selected", self._on_look, looks)
        about.add(self.look)
        row = Gtk.Box(spacing=26, homogeneous=True)
        for group in (now, about):
            group.set_valign(Gtk.Align.START)
            row.append(group)
        self.append(row)
        page.columns.append(row)

    @staticmethod
    def _titled(title, widget):
        whole = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        whole.append(Gtk.Label(label=title, xalign=0, margin_start=14, css_classes=["heading"]))
        whole.append(widget)
        return whole

    def _group(self, title, facts):
        group = Adw.PreferencesGroup(title=title)
        for key, name in facts:
            row = Adw.ActionRow(title=name)
            row.value = Gtk.Label(
                selectable=True, wrap=True, xalign=1, wrap_mode=Pango.WrapMode.WORD,
                natural_wrap_mode=Gtk.NaturalWrapMode.NONE,
                css_classes=["dim-label", "numeric"])
            row.add_suffix(row.value)
            group.add(row)
            self.facts[key] = row
        return group

    def _on_look(self, row, _param, looks):
        self.prefs["battery_look"] = looks[row.get_selected()]
        if self.battery:
            self.update(self.battery, self.on_ac, self.many)

    # ---- readings --------------------------------------------------------

    def _ask(self, name):
        """The history of Ubuntu, now and then, and only while the page is seen."""
        now = time.monotonic()
        if self.name == name and now - self.asked < ASK_SECONDS or not self.get_mapped():
            return
        if self.name != name:
            self.rows, self.usual = [], None
        self.name, self.asked = name, now

        def charge(rows):
            if self.name == name:
                self.rows = rows
                self._show_chart()

        def draw(rows):
            if self.name == name:
                self.usual = upower.usual_draw(rows)

        upower.history(name, "charge", DAY, 300, charge)
        upower.history(name, "rate", WEEK, 1500, draw)

    def _show_chart(self):
        battery = self.battery
        goal = battery["charge_stop"] if 0 < (battery["charge_stop"] or 0) < 100 else 100
        ahead = (battery["to_full"], goal) if battery["to_full"] else (
            battery["to_empty"], 0) if battery["to_empty"] else None
        self.chart.update(self.rows, battery["percent"], ahead)

    def _cards(self, battery, run):
        now, cards = time.time(), []
        stop = battery["charge_stop"] or 100
        if battery["to_full"]:
            cards.append((
                _("Until full") if stop >= 100 else _("Until {value}").format(
                    value=labels.percent(stop)),
                labels.duration(battery["to_full"]),
                _("about {time}, the last part is slower").format(
                    time=clock(now + battery["to_full"])) if stop > 85
                else f"≈ {clock(now + battery['to_full'])}"))
        if battery["to_empty"]:
            cards.append((_("Lasts for another"), labels.duration(battery["to_empty"]),
                          _("until about {time}").format(
                              time=clock(now + battery["to_empty"]))))
            if run:
                cards.append((_("A full battery lasts"), labels.duration(run),
                              _("at the present {value}").format(
                                  value=labels.watts(battery["calm"]))))
        elif self.usual and battery["energy"]:
            cards.append((_("Without mains it lasts"),
                          labels.duration(3600 * battery["energy"] / self.usual),
                          _("at your usual {value}").format(value=labels.watts(self.usual))))
        elif battery["energy"]:
            cards.append((_("Without mains it lasts"), labels.NO_DATA,
                          _("Known after five minutes on battery")))
        return cards

    def update(self, battery, on_ac, many):
        self.battery, self.on_ac, self.many = battery, on_ac, many
        look = self.prefs["battery_look"]
        built_in = battery["built_in"] if look == "auto" else look == "built-in"
        self._ask(battery["name"])
        self.title.set_label(f"{_('Battery')} {battery['name']}" if many else _("Battery"))
        count, beside = battery["cells"], battery["beside"]
        self.note.set_label(" ".join(filter(None, (
            _("The picture follows the voltage: {count} cells in a row.").format(count=count)
            if count and count > 1 else _("The picture follows the voltage: one cell.")
            if count else _("Linux does not tell enough to count the cells."),
            _("By their capacity, {count} round cells work side by side.").format(
                count=beside) if beside > 1 else ""))))

        draw = battery["calm"] if battery["to_empty"] else self.usual
        run = 3600 * battery["energy_full"] / draw if draw and battery["energy_full"] else None
        self.pack.update(battery, built_in, self._cards(battery, run))
        self._show_chart()
        self.wear_box.set_visible(bool(battery["energy_design"] and battery["energy_full"]))
        if battery["energy_design"] and battery["energy_full"]:
            self.wear.update(battery)

        amount = lambda wh, ah: ", ".join(filter(None, (
            wh and labels.energy(wh), ah and f"{ah:.2f} " + _("Ah"))))
        volts = lambda value: value and f"{value:.2f} " + _("V")
        texts = {
            "percent": ", ".join(filter(None, (
                labels.percent(battery["percent"]),
                battery["energy"] and labels.energy(battery["energy"])))),
            "watts": battery["watts"] and labels.watts(battery["watts"]),
            "amps": battery["amps"] and f"{battery['amps']:.2f} " + _("A"),
            "volts": volts(battery["volts"]), "cell_volts": volts(battery["cell_volts"]),
            "temperature": battery["temperature"] and labels.degrees(battery["temperature"]),
            "to_full": battery["to_full"] and labels.duration(battery["to_full"]),
            "to_empty": battery["to_empty"] and labels.duration(battery["to_empty"]),
            "whole_charge": battery["whole_charge"]
            and labels.duration(battery["whole_charge"]),
            "whole_run": run and labels.duration(run),
            "usual": self.usual and labels.watts(self.usual),
            "place": _("Built-in") if battery["built_in"] else _("Removable"),
            "cells": count and (
                _("{count} in a row").format(count=count) if beside == 1
                else _("{count} in a row, {beside} side by side").format(
                    count=count, beside=beside)),
            "chemistry": battery["chemistry"],
            "health": battery["health"] and labels.percent(battery["health"]),
            "full": amount(battery["energy_full"], battery["charge_full"]),
            "design": amount(battery["energy_design"], battery["charge_design"]),
            "volts_design": volts(battery["volts_design"]),
            "cycles": battery["cycles"] and str(battery["cycles"]),
            "made": battery["made"], "maker": battery["maker"], "model": battery["model"],
            "serial": battery["serial"],
            "charge_stop": battery["charge_stop"] and labels.percent(battery["charge_stop"]),
        }
        for key, text in texts.items():
            row = self.facts[key]
            row.set_visible(bool(text))
            if row.value.get_label() != (text or ""):
                row.value.set_label(text or "")
        self.facts["place"].set_subtitle({
            "acpi": _("The computer says so"), "bios": _("The BIOS says so"),
            "cells": _("A guess from the kind of cells"),
        }.get(battery["built_in_source"], _("A guess: Linux does not tell")))
        self.facts["cells"].set_subtitle(_("Worked out from voltage and capacity"))
        self.set_visible(True)
