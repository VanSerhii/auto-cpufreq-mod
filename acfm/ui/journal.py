"""The history of a day, a week or a month, and what the modes have brought."""
import math
import time
from gettext import gettext as _

from gi.repository import Adw, Gtk

from . import labels
from .art import (WHITE_TEXT, Canvas, box, fade, heat, heat_stops, mix, mode_color, rounded,
                  smooth)
from .battery import clock, level_color
from .pages import Page
from .scenes import axis, warmth

ASK_SECONDS = 60
MODES = ("power-saver", "balanced", "performance")


class HistoryChart(Canvas):
    """Temperature, power and charge above one time axis, with the modes below."""

    __gtype_name__ = "AcfmHistoryChart"
    LANE = 128

    def __init__(self):
        super().__init__(height=3 * self.LANE + 84, min_width=300)
        self.data, self.lanes, self.hot, self.pointer = None, [], 100, None
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda _c, x, _y: self._point(x))
        motion.connect("leave", lambda _c: self._point(None))
        self.add_controller(motion)

    def _point(self, x):
        self.pointer = x
        self.queue_draw()

    def height_for(self, _width):
        return len(self.lanes) * self.LANE + 84

    def update(self, data):
        self.data, rows = data, data["rows"]
        has = lambda key: any(r[key] is not None for r in rows)
        lanes = [key for key in ("temperature", "power", "percent") if has(key)]
        if lanes != self.lanes:
            self.lanes = lanes
            self.queue_resize()
        self.queue_draw()

    def _when(self, moment):
        day = time.localtime(moment)
        if self.data["range"] == "day":
            return clock(moment)
        return f"{labels.weekdays()[day.tm_wday]} {day.tm_mday}.{day.tm_mon:02}, {clock(moment)}"

    def draw(self, paint, width, height):
        if not self.data or not self.data["rows"]:
            return
        data, rows = self.data, self.data["rows"]
        label = min(170, width * 0.27)
        left, right = label + 46, width - 16
        since, until, step = data["since"], data["until"], data["step"]
        x_of = lambda t: left + (right - left) * (max(since, min(until, t)) - since) / (
            until - since)
        middle = lambda r: x_of(r["start"] + step / 2)
        bottom = 22 + len(self.lanes) * self.LANE
        self._mains(paint, rows, x_of, bottom)
        self._axis(paint, x_of, since, until, bottom, width)
        chosen = None
        if self.pointer is not None and self.pointer > left - 6:
            chosen = min(rows, key=lambda r: abs(middle(r) - self.pointer))
        for index, key in enumerate(self.lanes):
            self._lane(paint, key, 22 + index * self.LANE, left, right, middle, rows, chosen,
                       label)
        for name, start, end in self._spans(rows, lambda r: r["profile"]):
            x = x_of(start)  # One strip tells which mode was on.
            paint.to.append_color(mode_color(paint, name), box(
                x, bottom + 26, max(1.0, x_of(end) - x), 9))
        paint.text(_("Mode"), 14, bottom + 22, 9.5, paint.dim, 500, width=label - 10)
        x = left if width > 560 else 14
        for name in MODES:
            paint.dot(x + 5, bottom + 49, 4, mode_color(paint, name))
            x += 16 + paint.text(labels.profile(name), x + 14, bottom + 41, 9, paint.dim)[0] + 14
        if chosen:
            x = middle(chosen)
            paint.line(x, 20, x, bottom + 38, fade(paint.ink, 0.6))
            parts = [self._when(chosen["start"]), labels.profile(chosen["profile"])]
            if chosen["draw"]:
                parts.append(_("whole computer {value}").format(
                    value=labels.watts(chosen["draw"])))
            paint.text(", ".join(parts), x, 0, 10, paint.ink, 600,
                       0 if x < width * 0.4 else 1 if x > width * 0.7 else 0.5)

    def _spans(self, rows, of):
        """(value, start, end) of neighbours with the same value, as one piece."""
        step, spans = self.data["step"], []
        for row in rows:
            value, start = of(row), row["start"]
            if spans and spans[-1][0] == value and start - spans[-1][2] < step / 2:
                spans[-1][2] = start + step
            else:
                spans.append([value, start, start + step])
        return spans

    def _mains(self, paint, rows, x_of, bottom):
        """The time on mains is a little lighter."""
        if not any(r["percent"] is not None for r in rows):
            return
        for plugged, start, end in self._spans(
                rows, lambda r: r["seconds"] and r["away"] < r["seconds"] / 2):
            if plugged:
                x = x_of(start)
                paint.to.append_color(fade(paint.ink, 0.05), box(
                    x, 20, x_of(end) - x, bottom - 20))

    def _axis(self, paint, x_of, since, until, bottom, width):
        kind, day = self.data["range"], list(time.localtime(since)[:3])
        hours = (3 if width > 640 else 6) if kind == "day" else 24
        every = 1 if kind != "month" else 3 if width > 640 else 7
        count = 0
        while True:
            for hour in range(0, 24, hours):
                at = time.mktime((*day, hour, 0, 0, 0, 0, -1))
                if at > until:
                    return
                if at < since or count % every:
                    continue
                x, local = x_of(at), time.localtime(at)
                paint.line(x, 22, x, bottom, fade(paint.ink, 0.08))
                text = clock(at) if kind == "day" else (
                    labels.weekdays()[local.tm_wday] if kind == "week"
                    else f"{local.tm_mday}.{local.tm_mon:02}")
                paint.text(text, x, bottom + 5, 8.5, paint.dim, 400, 0.5)
            day[2] += 1
            count += 1

    def _lane(self, paint, key, y, left, right, middle, rows, chosen, label):
        top, low_y = y + 16, y + self.LANE - 14
        values = [r[key] for r in rows if r[key] is not None]
        tops = [r["hottest"] for r in rows if r["hottest"] is not None]
        draws = [r["draw"] for r in rows if r["draw"] is not None]
        if key == "temperature":
            low, high, step = axis(min(values), max(tops or values), 20)
            title, unit, write = _("Temperature"), "°C", lambda v: f"{v:.0f}"
        elif key == "power":
            low, high, step = axis(0, max(values + draws), 4)
            title, unit, write = _("Power draw"), _("W"), lambda v: f"{v:.1f}"
        else:
            low, high, step = 0, 100, 25
            title, unit, write = _("Charge"), "%", lambda v: f"{v:.0f}"
        y_of = lambda v: low_y - (low_y - top) * (max(low, min(high, v)) - low) / (high - low)
        count = round((high - low) / step)
        for index in range(count + 1):
            value = low + index * step
            paint.line(left, y_of(value), right, y_of(value),
                       fade(paint.ink, 0.30 if index == 0 else 0.10))
            if index in (0, count) or index % 2 == 0 and count > 2:
                digits = 0 if step >= 1 else 1
                paint.text(f"{value:.{digits}f}", left - 8, y_of(value) - 6.5 * paint.text_scale,
                           8.5, paint.dim, 400, 1)
        runs = lambda name: self._runs(rows, name, middle, y_of)
        area, ends = box(left, top - 4, right - left, low_y - top + 8), ((0, low_y), (0, top))
        shown = chosen or rows[-1]
        note = _("from {low} to {high}").format(
            low=write(min(values)), high=f"{write(max(tops if key == 'temperature' else values))}"
            f" {unit}")
        now = shown[key]
        big = f"{write(now)} {unit}" if now is not None else labels.NO_DATA
        if key == "temperature":
            stops = heat_stops(low=0.25 + 0.75 * warmth(low, self.hot),
                               high=0.25 + 0.75 * warmth(high, self.hot))
            for run in runs("hottest"):
                paint.fill_gradient(smooth(run, low_y), area, *ends,
                                    [(o, fade(c, 0.05 + 0.33 * o)) for o, c in stops])
            for run in runs(key):
                paint.stroke_gradient(smooth(run), 2.2, area, *ends, stops)
        elif key == "power":
            for run in runs("draw"):
                paint.stroke(smooth(run), 1.8, fade(paint.ink, 0.65), [1, 4])
            for run in runs(key):
                paint.fill_gradient(smooth(run, low_y), area, *ends,
                                    [(0, fade(paint.accent, 0.05)), (1, fade(paint.accent, 0.4))])
                paint.stroke(smooth(run), 2.2, paint.accent)
            if draws:
                note = _("dotted: the whole computer")
        else:
            color = level_color((now if now is not None else 60) / 100)
            for run in runs(key):
                paint.fill_gradient(smooth(run, low_y), area, *ends,
                                    [(0, fade(color, 0.06)), (1, fade(color, 0.42))])
                paint.stroke(smooth(run), 2.2, color)
        paint.text(title, 14, top - 8, 9.5, paint.dim, 500, width=label - 8)
        paint.text(big, 14, top + 8, 16, paint.ink, 400, width=label - 8)
        paint.text(note, 14, top + 38, 9, paint.dim, 400, width=label - 8)
        if chosen and now is not None:
            paint.dot(middle(chosen), y_of(now), 4.5, paint.ink)

    def _runs(self, rows, key, x_of, y_of):
        """Lines without a bridge over the hours when the computer was off."""
        run, before = [], None
        for row in [*rows, {"start": 1e12, key: None}]:
            if row[key] is None or before and row["start"] - before > 1.5 * self.data["step"]:
                if len(run) == 1:
                    (x, y), = run
                    run = [(x - 1.5, y), (x + 1.5, y)]
                if run:
                    yield run
                run = []
            if row[key] is not None:
                run.append((x_of(row), y_of(row[key])))
                before = row["start"]


class ModeBars(Canvas):
    """How long a full battery lasts in each mode, by what was really measured."""

    __gtype_name__ = "AcfmModeBars"

    def __init__(self):
        super().__init__(height=150, min_width=300)
        self.bars = []

    def update(self, modes, full):
        self.bars = [(name, modes[name]["watts"], 3600 * full / modes[name]["watts"])
                     for name in MODES if name in modes and modes[name]["watts"]]
        self.set_visible(bool(self.bars) and bool(full))
        self.show(seconds={name: s for name, _w, s in self.bars})
        self.describe(", ".join(f"{labels.profile(n)}: {labels.duration(s)}"
                                for n, _w, s in self.bars))
        self.queue_resize()

    def height_for(self, _width):
        return 16 + 58 * max(1, len(self.bars))

    def draw(self, paint, width, height):
        if not self.bars:
            return
        label = min(190, width * 0.34)
        longest = max(s for _n, _w, s in self.bars)
        for index, (name, watts, _s) in enumerate(self.bars):
            y, seconds = 10 + 58 * index, self.values["seconds"][name]
            paint.text(labels.profile(name), 14, y, 11, paint.ink, 500, width=label - 20)
            paint.text(_("on average {value}").format(value=labels.watts(watts)), 14, y + 18,
                       9.5, paint.dim, width=label - 20)
            space = width - label - 24
            wide, color = max(96, space * seconds / longest), mode_color(paint, name)
            body = rounded(label, y, wide, 36, 9)  # Each bar is a battery.
            paint.fill_gradient(body, box(label, y, wide, 36), (label, y), (label, y + 36),
                                [(0, mix(color, WHITE_TEXT, 0.12)), (1, color)])
            paint.fill(rounded(label + wide + 2, y + 11, 5, 14, 2), color)
            dark = color.red * 0.3 + color.green * 0.59 + color.blue * 0.11 < 0.62
            ink = WHITE_TEXT if dark else mix(paint.ink, color, 0.0) if not paint.dark else (
                heat(0))
            paint.text(labels.duration(seconds), label + 14, y + 17 - 9 * paint.text_scale,
                       12, ink, 600, width=wide - 20)


class WearChart(Canvas):
    """The capacity that is left, month after month."""

    __gtype_name__ = "AcfmWearChart"

    def __init__(self):
        super().__init__(height=170, min_width=300)
        self.points = []

    def update(self, wear):
        self.points = wear[-24:]
        self.describe(", ".join(f"{p['month']}: {labels.percent(p['health'])}"
                                for p in self.points))
        self.queue_draw()

    def draw(self, paint, width, height):
        if not self.points:
            return
        left, right, top, bottom = 58, width - 24, 26, height - 28
        high = 100
        low = min(80, math.floor(min(p["health"] for p in self.points) / 10) * 10)
        step = 5 if low == 80 else 10 if low >= 50 else 20
        y_of = lambda v: bottom - (bottom - top) * (v - low) / (high - low)
        for index in range(round((high - low) / step) + 1):
            value = low + index * step
            paint.line(left, y_of(value), right, y_of(value), fade(paint.ink, 0.10))
            paint.text(f"{value:.0f} %", left - 8, y_of(value) - 6.5 * paint.text_scale, 8.5,
                       paint.dim, 400, 1)
        slots = max(6, len(self.points))
        place = [(left + (right - left) * (i + 0.5) / slots, y_of(p["health"]))
                 for i, p in enumerate(self.points)]
        if len(place) > 1:
            paint.fill_gradient(smooth(place, bottom), box(left, top, right - left, bottom - top),
                                (0, top), (0, bottom),
                                [(0, fade(paint.accent, 0.35)), (1, fade(paint.accent, 0.03))])
            paint.stroke(smooth(place), 2.2, paint.accent)
        every = max(1, round(len(place) * 56 / (right - left)))
        for index, ((x, y), item) in enumerate(zip(place, self.points)):
            paint.dot(x, y, 4.5, paint.accent)
            if (len(place) - 1 - index) % every:
                continue
            paint.text(labels.percent(item["health"]), x, y - 20 * paint.text_scale, 9.5,
                       paint.ink, 600, 0.5)
            year, month = item["month"].split("-")
            paint.text(f"{int(month):02}.{year[2:]}", x, bottom + 8, 8.5, paint.dim, 400, 0.5)


class HistoryPage(Page):
    def __init__(self, client):
        super().__init__(client)
        self.asked, self.range, self.full = 0.0, "day", None
        line = Gtk.Box(css_classes=["linked"], halign=Gtk.Align.CENTER, margin_top=6)
        self.buttons, first = {}, None
        for name, title in (("day", _("Day")), ("week", _("Week")), ("month", _("Month"))):
            button = Gtk.ToggleButton(label=title, group=first, width_request=110)
            first = first or button
            button.connect("toggled", self._on_range, name)
            line.append(button)
            self.buttons[name] = button
        self.add(line)
        self.chart = self.add(HistoryChart())
        self.empty = self.add(Adw.StatusPage(
            icon_name="document-open-recent-symbolic", title=_("The history begins now"),
            description=_("The first line appears after a few minutes. The service writes it "
                          "even when this window is closed.")))

        self.gain_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_start=14)
        words.append(Gtk.Label(label=_("What the modes bring on battery"), xalign=0,
                               css_classes=["title-3"]))
        words.append(Gtk.Label(label=_("So long a full battery would last"), xalign=0,
                               wrap=True, css_classes=["dim-label"]))
        self.gain_box.append(words)
        self.modes = ModeBars()
        self.gain_box.append(self.modes)
        self.verdict = Gtk.Label(wrap=True, xalign=0, margin_start=14, margin_end=14)
        self.gain_box.append(self.verdict)
        self.add(self.gain_box)

        self.wear_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.wear_title = Gtk.Label(xalign=0, margin_start=14, css_classes=["title-3"],
                                    label=_("Capacity of the battery by month"))
        self.wear_note = Gtk.Label(xalign=0, wrap=True, margin_start=14,
                                   css_classes=["dim-label"])
        self.wear = WearChart()
        for widget in (self.wear_title, self.wear_note, self.wear):
            self.wear_box.append(widget)
        self.add(self.wear_box)

        keep = self.group()
        row = Adw.ActionRow(title=_("Stored on this computer only"), subtitle=_(
            "The last 35 days, without names of programs."))
        button = Gtk.Button(label=_("Clear…"), valign=Gtk.Align.CENTER)
        button.connect("clicked", self._on_clear)
        row.add_suffix(button)
        keep.add(row)
        self.add(keep)
        self.buttons["day"].set_active(True)
        self.connect("map", lambda _w: self.ask(True))

    def _on_range(self, button, name):
        if button.get_active():
            self.range = name
            self.ask(True)

    def ask(self, now=False):
        if self.get_mapped() and (now or time.monotonic() - self.asked >= ASK_SECONDS):
            self.asked = time.monotonic()
            self.client.load_journal(self.range, self.on_journal)

    def on_capabilities(self, facts):
        self.chart.hot = facts["temp_critical"] or 100

    def on_snapshot(self, snapshot):
        full = sum(b["energy_full"] or 0 for b in snapshot["sample"]["batteries"])
        self.full = full or None
        self.ask()

    def on_journal(self, data):
        if data["range"] != self.range:
            return
        self.chart.set_visible(bool(data["rows"]))
        self.empty.set_visible(not data["rows"])
        self.chart.update(data)
        self.gain_box.set_visible(self.full is not None)
        if self.full:
            self.modes.update(data["modes"], self.full)
            self.verdict.set_label(self._verdict(data))
        wear = data["wear"]
        if wear:  # The battery that is inside now.
            wear = [w for w in wear if w["battery"] == wear[-1]["battery"]]
            self.wear.update(wear)
            self.wear_note.set_label(
                _("The curve grows by one point a month.") if len(wear) < 3 else
                _("In this time it has lost {value}.").format(value=labels.percent(
                    max(0, wear[0]["health"] - wear[-1]["health"]))))
        self.wear_box.set_visible(bool(wear))

    def _verdict(self, data):
        gain = data["gain"]
        if gain["seconds"] is not None:
            minutes = round(gain["seconds"] / 60)
            when = {"day": _("Within a day"), "week": _("Within a week"),
                    "month": _("Within a month")}[data["range"]]
            if minutes >= 1:
                return _("{when} Power Saver has made the battery last about {time} longer in "
                         "total than Balanced would. Only the same amount of work is "
                         "compared."
                         ).format(when=when, time=labels.duration(gain["seconds"]))
            return _("{when} Power Saver has brought no longer battery life than Balanced "
                     "at the same amount of work.").format(when=when)
        if gain["used"] < 600:
            return _("The comparison needs at least ten minutes on battery in Power Saver.")
        return _("To compare, the program also needs some time on battery in Balanced, about "
                 "ten minutes with similar work.")

    def _on_clear(self, _button):
        dialog = Adw.AlertDialog(
            heading=_("Clear the history?"),
            body=_("All readings, the wear by month and the comparison of the modes are lost."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("clear", _("Clear"))
        dialog.set_response_appearance("clear", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _d, answer: answer == "clear"
                       and self.client.clear_journal(lambda _v: self.ask(True)))
        dialog.present(self)
