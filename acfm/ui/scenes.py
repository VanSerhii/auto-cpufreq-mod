"""The infographics. Each one answers one question at a glance."""
import math
import time
from collections import deque
from gettext import gettext as _

from gi.repository import Gdk, Gsk, Gtk

from ..core.schedule import planned
from . import labels
from .art import (Canvas, Spinning, arc, box, fade, heat, heat_stops, mix, rgba, rounded, smooth)

WHITE = rgba("#ffffff")
SILICON = (rgba("#2a2c3a"), rgba("#14151f"))
COLD, NARROW = 25.0, 700  # °C where the heat scale starts; px for the tall layout.


def warmth(temperature, hot):
    if temperature is None:
        return 0.0
    return max(0.0, min(1.0, (temperature - COLD) / max(10, hot - COLD)))


def core_layout(cpus, kinds, width, height):
    """Rectangles for the cores: {cpu: (x, y, w, h)}, in the given area.
    Efficiency cores are drawn smaller, as on a real die."""
    groups = {}
    for cpu in cpus:
        groups.setdefault(kinds.get(cpu, ""), []).append(cpu)
    weights = {"efficiency": 0.55, "low-power": 0.45}
    space = {k: len(v) * weights.get(k, 1) for k, v in groups.items()}
    result, top = {}, 0.0
    for kind, members in groups.items():
        part = height * space[kind] / sum(space.values())
        count = len(members)
        columns = max(1, min(count, round(math.sqrt(count * width / max(1, part)))))
        while columns < count and count % columns:
            columns += 1
        rows = math.ceil(count / columns)
        for index, cpu in enumerate(members):
            result[cpu] = (width * (index % columns) / columns,
                           top + part * (index // columns) / rows,
                           width / columns, part / rows)
        top += part
    return result


def core_load(cores, cpus):
    """The mean of its threads, so that the cores together give the whole load."""
    return sum(cores.get(str(c)) or 0 for c in cpus) / max(1, len(cpus))


class Portrait(Canvas):
    """The processor as a thermal camera would see it, with callouts."""

    __gtype_name__ = "AcfmPortrait"

    def __init__(self):
        super().__init__(height=400, min_width=300)
        self.facts, self.kinds, self.threads = {}, {}, {}
        self.places, self.chosen = {}, None  # Where each core is drawn; under the pointer.
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_pointer)
        motion.connect("leave", lambda _c: self._choose(None))
        self.add_controller(motion)

    def _on_pointer(self, _controller, x, y):
        self._choose(next((core for core, (cx, cy, cw, ch) in self.places.items()
                           if cx <= x < cx + cw and cy <= y < cy + ch), None))

    def _choose(self, core):
        if core != self.chosen:
            self.chosen = core
            self.queue_draw()

    def set_facts(self, facts):
        self.facts, self.kinds = facts, facts["kinds"]
        # One tile for each core: {its first thread: all its threads}.
        self.threads = {str(cpus[0]): [str(c) for c in cpus]
                        for cpus in facts.get("chip", {}).get("core_cpus", ())}
        self.queue_draw()

    def height_for(self, width):
        return 600 if width < NARROW else 400

    def update(self, snapshot):
        sample, guard = snapshot["sample"], snapshot["guard"]
        speeds = sample["core_khz"]
        average = sum(speeds.values()) / len(speeds) if speeds else None
        self.show(
            cores={k: v or 0 for k, v in sample["core_load"].items()},
            speeds=dict(speeds), temperature=sample["temperature"], power=sample["power"],
            load=sample["load"], speed=average, guard=guard["limit"],
            fastest=max(speeds.values(), default=None),
            guarded=guard["enabled"], limiting=guard["active"],
            ceiling=snapshot["cpu"]["limit_khz"])
        self.describe(", ".join((
            f"{_('Temperature')}: {labels.degrees(sample['temperature'])}",
            f"{_('CPU power')}: {labels.watts(sample['power'])}",
            f"{_('Frequency')}: {labels.ghz(average)}",
            f"{_('CPU load')}: {labels.percent(sample['load'])}")))

    def draw(self, paint, width, height):
        now = self.values
        if not now or not self.facts:
            return
        tall = width < NARROW
        size = min(268, width - 80) if tall else 268
        cx, cy = width / 2, (size / 2 + 22) if tall else height / 2 - 14
        hot = self.facts["temp_critical"] or 100
        warm = warmth(now["temperature"], hot)
        # The chip lights the surface around it: the hotter, the brighter.
        reach = size * (0.95 + 0.35 * warm)
        paint.glow(cx, cy, reach, reach * 0.86, heat(
            0.30 + 0.6 * warm, (0.34 if paint.dark else 0.22) + 0.25 * warm))
        self._chip(paint, cx - size / 2, cy - size / 2, size)
        chosen = self._about(self.chosen) if self.chosen else ""
        paint.text(chosen or self.facts["model"], cx, cy + size / 2 + 20, 11,
                   paint.ink if chosen else paint.dim, 500, 0.5,
                   width=width - 24 if tall else min(width - 24, 480))

        callouts = [c for c in (
            self._temperature(now, hot), self._power(now), self._speed(now),
            (_("CPU load"), labels.percent(now["load"]), _("all cores"),
             (now["load"] or 0) / 100, (), None)) if c]
        if tall:
            cell, top = width / 2, size + 78
            for index, callout in enumerate(callouts):
                self._callout(paint, 14 + cell * (index % 2), top + 128 * (index // 2),
                              cell - 28, callout, None)
            return
        column = min(230, (width - size) / 2 - 78)
        slots = ((0, 26), (0, height - 160), (1, 26), (1, height - 160))
        for (right, top), callout in zip(slots, callouts):
            x = width - column - 14 if right else 14
            edge = cx + size / 2 + 13 if right else cx - size / 2 - 13
            end = cy + (-size * 0.27 if top < height / 3 else size * 0.27)
            self._callout(paint, x, top, column, callout, (edge, end, right))

    def _cores(self):
        """{core: its threads}. Without a known topology each thread is a core."""
        seen = self.values["cores"]
        cores = {core: [c for c in cpus if c in seen]
                 for core, cpus in self.threads.items() if core in seen}
        known = {c for cpus in cores.values() for c in cpus}
        return {**cores, **{c: [c] for c in seen if c not in known}}

    def _about(self, core):
        cores = self._cores()
        if core not in cores:
            return ""
        speeds = [self.values["speeds"].get(c) for c in cores[core]]
        shares = " + ".join(labels.percent(self.values["cores"][c]) for c in cores[core])
        return ", ".join(filter(None, (
            _("Core {number}").format(number=list(cores).index(core)),
            labels.ghz(max(filter(None, speeds))) if any(speeds) else "", shares)))

    def _temperature(self, now, hot):
        value = now["temperature"]
        if value is None:
            return None
        if now["limiting"]:
            note = _("The thermal guard is limiting the frequency")
        elif now["guarded"]:
            note = _("{value} below the guard").format(
                value=labels.degrees(max(0, now["guard"] - value)))
        else:
            note = _("The thermal guard is off")
        marks = ((warmth(now["guard"], hot), ""),) if now["guarded"] else ()
        return (_("Temperature"), labels.degrees(value), note, warmth(value, hot),
                marks, "heat")

    def _power(self, now):
        if now["power"] is None:
            return None
        limit = self.facts["power_limit"]
        note = _("of {value} allowed").format(value=labels.watts(limit)) if limit else (
            _("whole processor package"))
        return (_("CPU power"), labels.watts(now["power"]), note,
                now["power"] / self.facts["power_scale"], (), None)

    def _speed(self, now):
        if now["speed"] is None:
            return None
        low, high = self.facts["min_khz"], self.facts["max_khz"]
        place = lambda khz: (khz - low) / max(1, high - low)
        marks = [(place(self.facts["base_khz"]), "")] if self.facts["base_khz"] else []
        return (_("Frequency"), labels.ghz(now["speed"]),
                _("fastest core {value}").format(value=labels.ghz(now["fastest"])),
                place(now["speed"]), marks, None)

    def _callout(self, paint, x, y, width, callout, target):
        title, value, note, part, marks, kind = callout
        part = max(0.0, min(1.0, part))
        paint.text(title, x, y, 10.5, paint.dim, 500, width=width)
        paint.text(value, x, y + 17, 25, paint.ink, 300, width=width)
        bar = y + 71
        paint.fill(rounded(x, bar, width, 5, 3), paint.faint)
        filled = max(5, width * part)
        if kind == "heat":
            paint.fill_gradient(rounded(x, bar, filled, 5, 3), box(x, bar, width, 5),
                                (x, bar), (x + width, bar), heat_stops(low=0.2))
        else:
            paint.fill(rounded(x, bar, filled, 5, 3), paint.accent)
        for at, _name in marks:
            if 0 < at < 1:
                paint.line(x + width * at, bar - 4, x + width * at, bar + 9, paint.ink, 1.5)
        paint.text(note, x, bar + 13, 9.5, paint.dim, width=width)
        if target:
            edge, end, right = target
            start = x - 14 if right else x + width + 14
            knee = edge + 22 if right else edge - 22
            path = Gsk.PathBuilder.new()
            path.move_to(start, bar + 2.5)
            path.line_to(knee, bar + 2.5)
            path.line_to(edge, end)
            paint.stroke(path.to_path(), 1, fade(paint.ink, 0.35))
            paint.dot(edge, end, 3, paint.ink)

    def _chip(self, paint, x, y, size):
        now = self.values
        # Contact pads around the package.
        pads, pad = 13, size * 0.030
        for index in range(pads):
            at = size * (0.11 + 0.78 * index / (pads - 1)) - pad / 2
            for px, py, pw, ph in ((at, -9, pad, 12), (at, size - 3, pad, 12),
                                   (-9, at, 12, pad), (size - 3, at, 12, pad)):
                paint.fill(rounded(x + px, y + py, pw, ph, 2), rgba("#b99a5b"))
        body = rounded(x, y, size, size, 20)
        paint.fill_gradient(body, box(x, y, size, size), (x, y), (x + size, y + size),
                            [(0, SILICON[0]), (1, SILICON[1])])
        paint.stroke(body, 1, fade(WHITE, 0.14))
        paint.dot(x + 15, y + 15, 3, fade(WHITE, 0.4))  # Pin 1 mark.

        inset = size * 0.095
        dx, dy, inner = x + inset, y + inset, size - 2 * inset
        threads = self._cores()
        loads = {core: core_load(now["cores"], cpus) for core, cpus in threads.items()}
        cores = core_layout(list(threads), self.kinds, inner, inner)
        self.places = {core: (dx + cx, dy + cy, cw, ch)
                       for core, (cx, cy, cw, ch) in cores.items()}
        die = rounded(dx, dy, inner, inner, 8)
        paint.to.push_fill(die, Gsk.FillRule.WINDING)
        paint.to.append_color(heat(0), box(dx, dy, inner, inner))
        # Blurred first, so that heat runs from one core into the next.
        paint.to.push_blur(min(26, inner / 9))
        for cpu, (cx, cy, cw, ch) in cores.items():
            level = loads[cpu] / 100
            paint.to.append_color(heat(0.10 + 0.9 * level ** 0.7),
                                  box(dx + cx, dy + cy, cw, ch))
        paint.to.pop()
        paint.to.pop()
        for cpu, (cx, cy, cw, ch) in cores.items():
            level = loads[cpu] / 100
            left, top = dx + cx + 3, dy + cy + 3
            tile = rounded(left, top, cw - 6, ch - 6, 5)
            paint.stroke(tile, 2 if cpu == self.chosen else 1,
                         WHITE if cpu == self.chosen else fade(WHITE, 0.16 + 0.25 * level))
            ink = rgba("#1c1020") if level > 0.72 else WHITE
            pair = threads[cpu]
            if len(pair) > 1 and cw > 20 and ch > 20:  # How busy each thread is.
                wide = (cw - 6 - 8 - 3 * (len(pair) - 1)) / len(pair)
                for index, thread in enumerate(pair):
                    at, low = left + 4 + index * (wide + 3), top + ch - 6 - 7
                    paint.fill(rounded(at, low, wide, 3, 1.5), fade(ink, 0.25))
                    share = now["cores"][thread] / 100
                    if share > 0.01:
                        paint.fill(rounded(at, low, max(2, wide * share), 3, 1.5), ink)
                ch -= 7
            if cw < 40 or ch < 26:
                continue
            middle, big = left + cw / 2 - 3, min(17, cw / 5.2, ch / 2.6)
            text = labels.percent(loads[cpu])
            speed = max((now["speeds"].get(c) or 0 for c in pair), default=0)
            if ch > 62 and speed:
                paint.text(text, middle, top + ch / 2 - 3 - big * 1.35, big, ink, 500, 0.5)
                paint.text(labels.ghz(speed), middle, top + ch / 2 + big * 0.35, 8.5,
                           fade(ink, 0.75), 400, 0.5, cw - 10)
            else:
                small = min(big, 10)
                paint.text(text, middle, top + ch / 2 - 3 - small * 0.95, small, ink,
                           500, 0.5)


def axis(low, high, least, steps=4):
    """A round scale around the values: (start, end, step), at most `steps` steps.
    `least` keeps small noise small: the scale never covers less than that."""
    if high - low < least:
        low = max(0, low - (least - high + low) / 2)
        high = low + least
    size = 10 ** math.floor(math.log10((high - low) / steps))
    while True:
        for factor in (1, 2, 5):
            step = size * factor
            start = math.floor(low / step + 1e-6) * step
            end = math.ceil(high / step - 1e-6) * step
            if (end - start) / step <= steps + 1e-6:
                return start, end, step
        size *= 10


class Timeline(Canvas):
    """The last minutes of several readings on one time axis, each with a scale."""

    __gtype_name__ = "AcfmTimeline"
    SPANS = (60, 120, 180)  # Seconds on the time axis; it grows with the readings.
    GAP = 12  # A longer pause in the readings is left empty.

    def __init__(self, keys=("load", "average_khz", "power", "temperature"), lane=104):
        super().__init__(height=len(keys) * lane + 30, min_width=300)
        self.keys = keys
        self.rows = deque(maxlen=400)
        self.facts, self.pointer, self.guard = {}, None, None
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda _c, x, _y: self._point(x))
        motion.connect("leave", lambda _c: self._point(None))
        self.add_controller(motion)

    def _point(self, x):
        self.pointer = x
        self.queue_draw()

    def add(self, row):
        if self.rows and row["time"] <= self.rows[-1]["time"]:
            return  # The service has not measured again yet.
        self.rows.append(row)
        self._changed()

    def merge(self, rows):
        """Fill the time while the window was hidden from the service's memory."""
        known = {row["time"]: row for row in (*self.rows, *rows)}
        if known:
            self.rows = deque((known[t] for t in sorted(known)), maxlen=400)
            self._changed()

    def _changed(self):
        head = self.rows[-1]["time"]
        age = head - next(r["time"] for r in self.rows
                          if head - r["time"] <= self.SPANS[-1])
        self.span = next((s for s in self.SPANS if age <= s), self.SPANS[-1])
        self.shown = [r for r in self.rows if r["time"] > head - self.span - 6]
        self.steps, scales = {}, {}
        for key in self.keys:
            values = [r[key] for r in self.shown if r[key] is not None]
            if values:
                low, high, self.steps[key] = self._axis(key, min(values), max(values))
                scales[key] = {"low": low, "high": high}
        self.show(head=float(head), scales=scales)

    def _axis(self, key, low, high):
        if key == "load":
            return 0, 100, 25
        if key == "power":
            return axis(0, high, 4)
        if key == "average_khz":
            return axis(0, high, 1_000_000)
        if self.guard and high > self.guard - 8:
            high = max(high, self.guard)
        return axis(low, high, 16)

    def _lanes(self, paint):
        return [lane for lane in (
            (_("CPU load"), "load", paint.accent, 1, "%"),
            (_("Frequency"), "average_khz", mix(paint.accent, paint.ink, 0.55),
             1e6, _("GHz")),
            (_("CPU power"), "power", paint.accent, 1, _("W")),
            (_("Temperature"), "temperature", None, 1, "°C"),
        ) if lane[1] in self.keys and lane[1] in self.steps]

    def draw(self, paint, width, height):
        if not self.rows or not self.facts:
            return
        lanes = self._lanes(paint)
        if not lanes:
            return
        hot = self.facts["temp_critical"] or 100
        label = min(190, width * 0.29)
        left, right = label + 58, width - 16
        head, rows = self.values.get("head", self.rows[-1]["time"]), self.shown
        x_of = lambda time: right - (head - time) * (right - left) / self.span
        lane_height = (height - 30) / len(self.keys)
        bottom_of = lambda number: (number + 1) * lane_height - 10
        chosen = None
        if self.pointer is not None and self.pointer >= left - 8:
            chosen = min(range(len(rows)),
                         key=lambda i: abs(x_of(rows[i]["time"]) - self.pointer))

        self._time_axis(paint, left, right, len(lanes), lane_height, chosen is None)
        for number, (title, key, color, unit, name) in enumerate(lanes):
            bottom, top = bottom_of(number), number * lane_height + 14
            scale, step = self.values["scales"][key], self.steps[key]
            low, high = scale["low"], scale["high"]
            y_of = lambda v, b=bottom, t=top, lo=low, hi=high: (
                b - (b - t) * max(0, min(1, (v - lo) / (hi - lo))))
            digits = 0 if step >= unit else 1
            write = lambda v, d=digits, u=unit: f"{v / u:.{d}f}"

            count = round((high - low) / step)
            for index in range(count + 1):
                value = round(low / step) * step + index * step
                if not low - step * 0.01 <= value <= high + step * 0.01:
                    continue  # The scale is just moving to a new range.
                y = y_of(value)
                paint.line(left, y, right, y,
                           fade(paint.ink, 0.30 if index == 0 else 0.11))
                if index == count or index % 2 == 0 or count <= 2:
                    text = write(value) + (f" {name}" if index == count else "")
                    paint.text(text, left - 9, y - 6.5 * paint.text_scale, 8.5,
                               paint.dim, 400, 1)

            values = [r[key] for r in rows]
            real = [v for v in values if v is not None]
            current = values[chosen if chosen is not None else -1]
            fine = 2 if key == "average_khz" else 1 if key == "power" else 0
            exact = lambda v, d=fine, u=unit: f"{v / u:.{d}f}"
            space = label - 18
            paint.text(title, 14, top - 6, 9.5, paint.dim, 500, width=space)
            paint.text(f"{exact(current)} {name}" if current is not None else labels.NO_DATA,
                       14, top + 10, 16, paint.ink, 400, width=space)
            paint.text(_("from {low} to {high}").format(
                low=exact(min(real)), high=exact(max(real)) + (f" {name}" if label > 130 else "")),
                14, top + 40, 9, paint.dim, 400, width=space)

            area = box(left, top - 4, right - left, bottom - top + 8)
            paint.to.push_clip(box(left, top - 6, right - left + 1, bottom - top + 12))
            for run in self._runs(rows, key, x_of, y_of):
                fill = smooth(run, bottom)
                if key == "temperature":
                    # The colour belongs to the temperature, not to the height.
                    stops = heat_stops(low=0.25 + 0.75 * warmth(low, hot),
                                       high=0.25 + 0.75 * warmth(high, hot))
                    soft = [(o, fade(c, 0.06 + 0.4 * o)) for o, c in stops]
                    ends = (left, bottom), (left, top)
                    paint.fill_gradient(fill, area, *ends, soft)
                    paint.stroke_gradient(smooth(run), 2.2, area, *ends, stops)
                else:
                    paint.fill_gradient(fill, area, (left, top), (left, bottom),
                                        [(0, fade(color, 0.38)), (1, fade(color, 0.06))])
                    paint.stroke(smooth(run), 2.2, color)
            paint.to.pop()
            if key == "temperature" and self.guard and low < self.guard <= high:
                y = y_of(self.guard)
                paint.line(left, y, right, y, heat(0.68), 1.4, [5, 4])
                paint.text(f"{_('Thermal guard')} {labels.degrees(self.guard)}",
                           left + 6, y + 2, 8.5, paint.ink, 500)
            if current is not None:
                x = min(right, x_of(rows[chosen if chosen is not None else -1]["time"]))
                y = y_of(current)
                mark = color or heat(0.25 + 0.75 * warmth(current, hot))
                if chosen is not None:
                    paint.line(x, top - 4, x, bottom, fade(paint.ink, 0.4))
                paint.dot(x, y, 7, fade(mark, 0.28))
                paint.dot(x, y, 3.5, mark)
        if chosen is not None:
            ago = round(rows[-1]["time"] - rows[chosen]["time"])
            x = max(left + 34, min(right - 34, x_of(rows[chosen]["time"])))
            paint.text(self._ago(ago), x, height - 24, 9, paint.ink, 600, 0.5)

    @staticmethod
    def _ago(seconds):
        if seconds <= 0:
            return _("now")
        if seconds % 60 == 0:
            return _("{count} min ago").format(count=seconds // 60)
        return _("{count} s ago").format(count=seconds)

    def _time_axis(self, paint, left, right, lanes, lane_height, named):
        """Upright lines through all charts, so that events can be compared."""
        small = 10 if self.span == 60 else 30
        # As many names as fit side by side.
        large = next((n for n in (30, 60) if (right - left) * n / self.span > 130), self.span)
        for ago in range(0, self.span + 1, small):
            x = right - ago * (right - left) / self.span
            for number in range(lanes):
                paint.line(x, number * lane_height + 14, x, (number + 1) * lane_height - 10,
                           fade(paint.ink, 0.11 if ago % large == 0 else 0.05))
            if named and ago % large == 0:
                paint.text(self._ago(ago), x, lanes * lane_height - 2, 9, paint.dim, 400,
                           1 if ago == 0 else 0 if ago == self.span else 0.5)

    def _runs(self, rows, key, x_of, y_of):
        run, before = [], None
        for row in rows:
            value = row[key]
            if before is not None and row["time"] - before > self.GAP:
                if len(run) > 1:
                    yield run
                run = []
            before = row["time"]
            if value is None:
                if len(run) > 1:
                    yield run
                run = []
            else:
                run.append((x_of(row["time"]), y_of(value)))
        if len(run) > 1:
            yield run


class SpeedRuler(Canvas):
    """Where every core runs between its slowest and fastest speed."""

    __gtype_name__ = "AcfmSpeedRuler"

    def __init__(self):
        super().__init__(height=190, min_width=300)
        self.facts = {}

    def update(self, snapshot):
        self.show(speeds=dict(snapshot["sample"]["core_khz"]),
                  ceiling=snapshot["cpu"]["limit_khz"],
                  turbo=1.0 if snapshot["cpu"]["turbo"] is not False else 0.0)
        speeds = snapshot["sample"]["core_khz"].values()
        self.describe(", ".join(labels.ghz(s) for s in speeds))

    def draw(self, paint, width, height):
        facts, now = self.facts, self.values
        if not facts or not facts["max_khz"] or not now:
            return
        low, high = facts["min_khz"], facts["max_khz"]
        left, right, axis = 24, width - 24, height - 58
        place = lambda khz: left + (right - left) * max(0, min(1, (khz - low) / (high - low)))
        base = facts["base_khz"]
        if base and low < base < high:
            paint.fill_gradient(
                rounded(place(base), axis - 92, right - place(base), 92, 10),
                box(place(base), axis - 92, right - place(base), 92),
                (place(base), 0), (right, 0),
                [(0, fade(paint.accent, 0.05)), (1, fade(paint.accent, 0.26))])
            # Above the area, because the dots of many cores fill it.
            paint.text(_("Turbo boost"), right, axis - 114, 9.5,
                       fade(paint.ink, 0.35 + 0.45 * now["turbo"]), 500, 1)
        paint.line(left, axis, right, axis, fade(paint.ink, 0.45), 2)
        step = 500_000 if high - low > 1_500_000 else 250_000
        if width < 520:
            step *= 2
        tick = math.ceil(low / step) * step
        while tick <= high:
            paint.line(place(tick), axis, place(tick), axis + 7, fade(paint.ink, 0.45))
            tick += step
        paint.text(labels.ghz(low), left, axis + 14, 9.5, paint.dim)
        paint.text(labels.ghz(high), right, axis + 14, 9.5, paint.dim, 400, 1)
        if base and place(base) - left > 90 and right - place(base) > 90:
            paint.line(place(base), axis - 92, place(base), axis + 7,
                       fade(paint.ink, 0.3), 1, [3, 4])
            paint.text(_("base {value}").format(value=labels.ghz(base)), place(base),
                       axis + 14, 9.5, paint.dim, 400, 0.5)
        ceiling = now["ceiling"]
        if ceiling and ceiling < high * 0.995:
            x = place(ceiling)
            paint.fill(rounded(x, axis - 92, right - x, 92, 4), fade(paint.ink, 0.12))
            paint.line(x, axis - 92, x, axis, paint.ink, 2)
            paint.text(labels.ghz(ceiling), x - 8, axis - 86, 10, paint.ink, 600, 1)
        # Cores that run at a similar speed are stacked, so none is hidden.
        radius = 8 if len(now["speeds"]) <= 16 else 5
        columns = {}
        for cpu, khz in sorted(now["speeds"].items(), key=lambda item: item[1]):
            x = place(khz)
            slot = round(x / (2 * radius + 2))
            level = columns[slot] = columns.get(slot, 0) + 1
            y = axis - 4 - radius - (level - 1) * (2 * radius + 3)
            color = heat(0.3 + 0.6 * (khz - low) / (high - low))
            paint.dot(x, y, radius, color)
            if radius == 8:
                paint.text(cpu, x, y - 7.5 * paint.text_scale, 7.5, WHITE, 600, 0.5)


class CoreStrips(Canvas):
    """A strip for each core: the last minutes of its load in thermal colours."""

    __gtype_name__ = "AcfmCoreStrips"
    POINTS = 90

    def __init__(self):
        super().__init__(height=120, min_width=300)
        self.rows, self.kinds, self.count = deque(maxlen=self.POINTS), {}, 0
        self.speeds, self.time = {}, None

    def height_for(self, width):
        return 12 + self.count * self._row()

    def _row(self):
        return 34 if self.count <= 8 else 24 if self.count <= 24 else 16

    def add(self, sample):
        self.speeds = sample["core_khz"]
        if sample["time"] == self.time:
            return
        self.time = sample["time"]
        loads = sample["core_load"]
        if len(loads) != self.count:
            self.count = len(loads)
            self.rows.clear()
            self.queue_resize()
        self.rows.append(loads)
        self.queue_draw()
        self.describe(", ".join(f"CPU {k}: {labels.percent(v)}" for k, v in loads.items()))

    def replace(self, rows):
        self.rows.clear()
        self.time = None
        speeds = self.speeds
        for row in rows:
            self.add({**row, "core_khz": speeds})

    def draw(self, paint, width, height):
        if not self.rows:
            return
        row, letters = self._row(), {"efficiency": "E", "low-power": "LP", "performance": "P"}
        left, right = 96, width - (150 if width > 520 else 62)
        step = (right - left) / self.POINTS
        size = 9.5 if row > 20 else 8
        for number, cpu in enumerate(self.rows[-1]):
            top = 6 + number * row
            middle = top + row / 2 - size * paint.text_scale
            kind = letters.get(self.kinds.get(cpu, ""), "")
            paint.text(f"CPU {cpu}", 14, middle, size, paint.ink, 500)
            if kind:
                paint.text(kind, left - 12, middle, size, paint.dim, 400, 1)
            paint.to.push_fill(rounded(left, top + 2, right - left, row - 5, 4),
                               Gsk.FillRule.WINDING)
            paint.to.append_color(fade(paint.ink, 0.07), box(left, top, right - left, row))
            offset = self.POINTS - len(self.rows)
            for index, loads in enumerate(self.rows, offset):
                level = (loads.get(cpu) or 0) / 100
                paint.to.append_color(heat(0.08 + 0.92 * level ** 0.7),
                                      box(left + index * step, top, step + 0.6, row))
            paint.to.pop()
            paint.text(labels.percent(self.rows[-1][cpu]), right + 46, middle, size,
                       paint.ink, 500, 1)
            if width > 520:
                paint.text(labels.ghz(self.speeds.get(cpu)), width - 14, middle, size,
                           paint.dim, 400, 1)


class LimitStrips(Canvas):
    """When each limit was in force during the last minutes of work."""

    __gtype_name__ = "AcfmLimitStrips"
    ROW, POINTS = 44, 90

    def __init__(self):
        super().__init__(height=120, min_width=300)
        self.rows, self.names, self.time = deque(maxlen=self.POINTS), [], None

    def height_for(self, width):
        return 40 + len(self.names) * self.ROW

    def set_names(self, names):
        self.names = names
        self.queue_resize()

    def replace(self, rows):
        self.rows.clear()
        self.time = None
        for row in rows:
            self.add(row)

    def add(self, row):
        if row["time"] == self.time or "held" not in row:
            return
        self.time = row["time"]
        self.rows.append(row["held"])
        self.describe(self.summary())
        self.queue_draw()

    def summary(self):
        now = self.rows[-1] if self.rows else None
        if now is None:
            return _("Now: not busy, so nothing holds it back")
        if not now:
            return _("Now: nothing holds it back")
        words = labels.limits()
        return _("Now: {reasons}").format(
            reasons=", ".join(words[n][0] for n in now if n in words))

    def draw(self, paint, width, height):
        if not self.names:
            return
        paint.text(self.summary(), 14, 2, 12, paint.ink, 600, width=width - 28)
        busy = [held for held in self.rows if held is not None]
        left, right = min(300, width * 0.42), width - 74
        step = (right - left) / self.POINTS
        words, offset = labels.limits(), self.POINTS - len(self.rows)
        for number, name in enumerate(self.names):
            top = 36 + number * self.ROW
            count = sum(name in held for held in busy)
            title, note = words[name]
            ink = paint.ink if count else paint.dim
            paint.text(title, 14, top, 10.5, ink, 500, width=left - 26)
            paint.text(note, 14, top + 17 * paint.text_scale, 8.5, paint.dim, 400,
                       width=left - 26)
            color = (paint.accent if name in ("cores", "settings")
                     else heat({"heat": 0.72, "guard": 0.72}.get(name, 0.6)))
            paint.to.push_fill(rounded(left, top + 5, right - left, 20, 5),
                               Gsk.FillRule.WINDING)
            paint.to.append_color(fade(paint.ink, 0.07),
                                  box(left, top, right - left, self.ROW))
            for index, held in enumerate(self.rows, offset):
                if held is not None:
                    paint.to.append_color(
                        color if name in held else fade(paint.ink, 0.08),
                        box(left + index * step, top, step + 0.6, self.ROW))
            paint.to.pop()
            share = 100 * count / len(busy) if len(busy) > 4 else None  # Too few to tell.
            paint.text(labels.percent(share), width - 14, top + 6, 10.5, ink, 500, 1)


class PowerFlow(Canvas):
    """Where the electricity comes from and how much the processor takes."""

    __gtype_name__ = "AcfmPowerFlow"

    def __init__(self):
        super().__init__(height=300, min_width=300)
        self.facts = {}

    def update(self, snapshot, energy):
        sample = snapshot["sample"]
        battery = sample["batteries"][0] if sample["batteries"] else None
        self.show(on_ac=sample["on_ac"], power=sample["power"], energy=energy,
                  battery=battery and (battery["percent"] or 0),
                  status=battery and battery["status"],
                  drain=battery and battery["watts"])
        source = _("Mains") if sample["on_ac"] else _("Battery")
        self.describe(f"{source}, {_('CPU power')}: {labels.watts(sample['power'])}")

    def draw(self, paint, width, height):
        now = self.values
        if not now or not self.facts:
            return
        limit = self.facts["power_scale"]
        radius = min(82, width * 0.17)
        cx, cy = width - radius - 34, height / 2 - 8
        source = 24 + 34
        # The ribbon grows with the power that flows through it.
        share = max(0.0, min(1.0, (now["power"] or 0) / limit))
        thick = 5 + 48 * share ** 0.6
        tone = heat(0.3 + 0.6 * share)
        path = Gsk.PathBuilder.new()
        middle = (source + cx) / 2
        x0, x1 = source + 40, cx - radius - 12
        thin = max(1.5, thick * 0.16)
        path.move_to(x0, cy - thin)
        path.cubic_to(middle, cy - thin, middle, cy - thick / 2, x1, cy - thick / 2)
        path.line_to(x1, cy + thick / 2)
        path.cubic_to(middle, cy + thick / 2, middle, cy + thin, x0, cy + thin)
        path.close()
        paint.fill_gradient(path.to_path(), box(x0, cy - 40, x1 - x0, 80), (x0, cy),
                            (x1, cy), [(0, fade(paint.accent, 0.55)), (1, tone)])

        if now["on_ac"] or now["battery"] is None:
            paint.dot(source, cy, 34, fade(paint.accent, 0.2))
            paint.icon("acfm-plug-symbolic", source, cy, 30, paint.accent)
            paint.text(_("Mains"), source, cy + 44, 10.5, paint.ink, 600, 0.5)
        else:
            self._battery(paint, source, cy, 40, 68, now["battery"] / 100)
            paint.text(_("Battery"), source, cy + 44, 10.5, paint.ink, 600, 0.5)
        if now["battery"] is not None:
            text = labels.percent(now["battery"])
            if now["on_ac"]:
                self._battery(paint, source, cy + 92, 18, 30, now["battery"] / 100)
                paint.text(f"{text}, {labels.battery_status(now['status']).lower()}",
                           source + 18, cy + 84, 10, paint.dim)
            else:
                paint.text(f"{text}, {labels.watts(now['drain'])}", source, cy + 62, 10,
                           paint.dim, 400, 0.5)

        paint.glow(cx, cy, radius * 1.6, radius * 1.6, fade(tone, 0.10 + 0.25 * share))
        paint.stroke(arc(cx, cy, radius, 0, 0.9999), 12, paint.faint)
        if share > 0:
            whole = box(cx - radius - 8, cy - radius - 8, 2 * radius + 16, 2 * radius + 16)
            paint.stroke_gradient(arc(cx, cy, radius, 0, max(0.012, share * 0.9999)), 12,
                                  whole, (cx, cy + radius), (cx, cy - radius),
                                  heat_stops(low=0.35))
        paint.text(labels.watts(now["power"]), cx, cy - 24, 21, paint.ink, 300, 0.5)
        paint.text(_("of {value} allowed").format(value=labels.watts(limit))
                   if self.facts["power_limit"] else _("CPU power"),
                   cx, cy + 14, 9, paint.dim, 400, 0.5, radius * 1.7)
        if now["energy"]:
            paint.text(_("{value} Wh used since the window was opened").format(
                value=f"{now['energy']:.2f}"), width / 2, height - 30, 10, paint.dim, 400,
                0.5, width - 28)

    @staticmethod
    def _battery(paint, cx, cy, width, height, level):
        x, y = cx - width / 2, cy - height / 2
        paint.fill(rounded(cx - width * 0.2, y - height * 0.07, width * 0.4, height * 0.1, 2),
                   paint.dim)
        body = rounded(x, y, width, height, width * 0.2)
        paint.fill(body, paint.faint)
        color = rgba("#e5484d") if level < 0.15 else paint.accent
        # Not a colour inside push_fill: GTK then colours the whole shape.
        paint.to.push_clip(box(x, y + height * (1 - level), width, height * level))
        paint.fill(body, color)
        paint.to.pop()
        paint.stroke(body, 1.5, paint.dim)


class RuleMap(Canvas):
    """Which rule is in force now, and which mode it leads to."""

    __gtype_name__ = "AcfmRuleMap"

    def __init__(self):
        super().__init__(height=280, min_width=300)
        self.settings, self.snapshot = None, None

    def update(self, settings=None, snapshot=None):
        self.settings = settings or self.settings
        self.snapshot = snapshot or self.snapshot
        if self.settings and self.snapshot:
            self.describe(labels.reason(self.snapshot))
        self.queue_draw()

    def draw(self, paint, width, height):
        settings, now = self.settings, self.snapshot
        if not settings or not now:
            return
        plan = [rule for rule in settings["schedule"] if rule["on"]]
        current = planned(plan, now["sample"]["on_ac"], time.localtime())
        asked = [("hold", "acfm-widget-symbolic", _("Another program asks for it"),
                  now["profile"].replace("-battery", ""), True)] if now["reason"] == "hold" else []
        low = [("low", "battery-low-symbolic", _("Battery is low"), "power-saver",
                bool(settings["low_percent"]))] if now["sample"]["batteries"] else []
        rules = [
            *low, *asked,
            ("app", "acfm-tools-symbolic", _("A listed program runs"), "performance",
             settings["app_rules"]),
            ("schedule", "alarm-symbolic", _("Time of the schedule"),
             (current or plan[0])["profile"] if plan else "balanced", bool(plan)),
            ("ac", "acfm-plug-symbolic", _("On mains power"), settings["ac_profile"], True),
            ("battery", "battery-good-symbolic", _("On battery"),
             settings["battery_profile"], True),
        ]
        modes = ("performance", "balanced", "power-saver")
        icons = {m: f"power-profile-{m}-symbolic" for m in modes}
        starts = [height * (0.12 + 0.76 * i / (len(rules) - 1)) for i in range(len(rules))]
        rows = [height * (0.17 + 0.33 * i) for i in range(3)]
        left, right = 38, width - 38
        text = width * (0.27 if width >= 620 else 0.3)
        size = 10.5 if width >= 620 else 9.5
        a, b = left + 30 + text, right - 30 - text * 0.9
        if width < 500:
            a, b = left + 34, right - 34
        for (key, icon, title, target, on), y in zip(rules, starts):
            active = now["reason"] == key
            color = paint.accent if active else fade(paint.ink, 0.5 if on else 0.22)
            end = rows[modes.index(target)]
            if on:
                path = Gsk.PathBuilder.new()
                path.move_to(a, y)
                path.cubic_to((a + b) / 2, y, (a + b) / 2, end, b, end)
                path = path.to_path()  # Only once: this empties the builder.
                if active:
                    paint.stroke(path, 14, fade(paint.accent, 0.22))
                paint.stroke(path, 4 if active else 1.5,
                             color if active else fade(paint.ink, 0.28))
            paint.dot(left, y, 21, fade(color, 0.2))
            paint.icon(icon, left, y, 18, color)
            if width >= 500:
                paint.text(title, left + 32, y - 9 * paint.text_scale, size,
                           paint.ink if active else fade(paint.ink, 0.62 if on else 0.35),
                           600 if active else 400, width=text)
        running = now["profile"].replace("-battery", "")
        for mode, y in zip(modes, rows):
            active = mode == running
            color = paint.accent if active else fade(paint.ink, 0.5)
            paint.dot(right, y, 21, paint.accent if active else fade(color, 0.2))
            paint.icon(icons[mode], right, y, 18, WHITE if active and not paint.dark
                       else rgba("#101418") if active else color)
            if width >= 500:
                paint.text(labels.profile(mode), right - 32, y - 9 * paint.text_scale, size,
                           paint.ink if active else paint.dim, 600 if active else 400, 1,
                           text)


class FrequencyPicker(Canvas):
    """Every frequency of the processor as a bar. Click or drag to choose one."""

    __gtype_name__ = "AcfmFrequencyPicker"

    def __init__(self, on_pick):
        super().__init__(height=230, min_width=300)
        self.choices, self.base, self.chosen = [], 0, 0
        self.enabled, self._on_pick = False, on_pick
        self.set_focusable(True)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", lambda _g, x, _y: self._pick_at(x))
        drag.connect("drag-update", self._dragged)
        self.add_controller(drag)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)

    def _dragged(self, gesture, dx, _dy):
        _ok, x, _y = gesture.get_start_point()
        self._pick_at(x + dx)

    def _key(self, _keys, value, _code, _state):
        step = {Gdk.KEY_Left: -1, Gdk.KEY_Down: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: 1}.get(value)
        if step:
            self.move(step)
        return bool(step)

    def _pick_at(self, x):
        self.grab_focus()
        left, width = 14, self.get_width() - 28
        index = int((x - left) * len(self.choices) / max(1, width))
        self._pick(index)

    def move(self, step):
        self._pick(self.choices.index(self.chosen) + step)

    def _pick(self, index):
        khz = self.choices[max(0, min(len(self.choices) - 1, index))]
        if self.enabled and khz != self.chosen:
            self.set_chosen(khz)
            self._on_pick(khz)

    def set_chosen(self, khz):
        self.chosen = khz
        self.show(chosen=float(khz))
        self.describe(labels.ghz(khz))

    def draw(self, paint, width, height):
        if not self.choices or not self.values:
            return
        left, right, bottom, top = 14, width - 14, height - 28, 48
        count = len(self.choices)
        step = (right - left) / count
        high = self.choices[-1]
        level = lambda khz: bottom - (bottom - top) * khz / high
        chosen, now = self.values["chosen"], self.values.get("speed")
        if not self.enabled:
            paint.to.push_opacity(0.35)
        for index, khz in enumerate(self.choices):
            y, x = level(khz), left + index * step
            color = heat(0.18 + 0.72 * khz / high) if khz <= chosen + 1 else (
                fade(paint.ink, 0.13))
            paint.fill(rounded(x + step * 0.12, y, step * 0.76, bottom - y,
                               min(5, step / 3)), color)
        place = lambda khz: left + (min(
            range(count), key=lambda i: abs(self.choices[i] - khz)) + 0.5) * step
        nearest = min(self.choices, key=lambda c: abs(c - chosen))
        x = max(left + 40, min(right - 40, place(nearest)))
        paint.text(labels.ghz(nearest), x, 6, 15, paint.ink, 600, 0.5)
        if now:
            y = level(min(now, high))
            paint.line(left, y, right, y, fade(paint.ink, 0.55), 1.2, [4, 4])
            # Above the bars that stand behind the words.
            behind = self.choices[min(count - 1, int(110 / step))]
            paint.text(_("now {value}").format(value=labels.ghz(now)), left,
                       min(y, level(behind)) - 18, 9, paint.ink, 500)
        marks = [(self.choices[0], 0.0), (high, 1.0)]
        if self.base and place(self.base) - left > 110 and right - place(self.base) > 110:
            marks.append((self.base, 0.5))
        for khz, align in marks:
            text = labels.ghz(khz)
            if align == 0.5:
                text = _("base {value}").format(value=text)
                edge = place(khz) + step / 2
                paint.line(edge, top, edge, bottom + 6, fade(paint.ink, 0.35), 1, [3, 4])
            paint.text(text, {0.0: left, 0.5: place(khz) + step / 2, 1.0: right}[align],
                       bottom + 8, 9, paint.dim, 400, align)
        if not self.enabled:
            paint.to.pop()


class TuneChart(Canvas):
    """The steps of a search: speed under load as bars, coloured by heat."""

    __gtype_name__ = "AcfmTuneChart"
    ROW = 34

    def __init__(self):
        super().__init__(height=60, min_width=300)
        self.steps, self.hot = [], 100

    def height_for(self, width):
        return max(1, len(self.steps)) * self.ROW + 6

    def update(self, steps, hot):
        """steps: [(name, Measured or None while it runs, part done)]"""
        grown = len(steps) != len(self.steps)
        self.steps, self.hot = steps, hot
        if grown:
            self.queue_resize()
        self.queue_draw()
        self.describe(", ".join(
            f"{name}: {labels.ghz(done.khz)}" for name, done, _part in steps if done))

    def draw(self, paint, width, height):
        speeds = [done.khz for _name, done, _part in self.steps if done]
        if not self.steps:
            return
        # The bars start below the slowest result, so that small gains are seen.
        low = min(speeds, default=0) * 0.9
        high = max(speeds, default=1) * 1.01
        name_width, note_width = min(210, width * 0.34), min(210, width * 0.38)
        left, right = name_width + 14, width - note_width - 14
        for index, (name, done, part) in enumerate(self.steps):
            y = index * self.ROW + 6
            paint.text(name, 14, y + 3, 10, paint.ink, 500, width=name_width - 14)
            paint.fill(rounded(left, y + 4, right - left, 14, 7), fade(paint.ink, 0.10))
            if done is None:
                paint.fill(rounded(left, y + 4, max(14, (right - left) * part), 14, 7),
                           fade(paint.ink, 0.30))
                continue
            share = (done.khz - low) / max(1, high - low)
            paint.fill(rounded(left, y + 4, max(14, (right - left) * share), 14, 7),
                       heat(0.2 + 0.7 * warmth(done.temperature, self.hot)))
            note = _("miscalculated") if done.failed else ", ".join(
                t for t in (labels.ghz(done.khz), labels.degrees(done.temperature),
                            labels.watts(done.power) if done.power is not None else "") if t)
            paint.text(note, right + 12, y + 3, 9.5, paint.ink, 400, width=note_width)


class MethodPicture(Canvas):
    """How soon the speed follows the work: at once, or with the next look."""

    __gtype_name__ = "AcfmMethodPicture"

    def __init__(self, method):
        super().__init__(height=150, min_width=240)
        self.method = method
        self.describe(_("Work and speed over a few seconds"))

    def draw(self, paint, width, height):
        left, right, top, bottom = 4, width - 4, 34, height - 24
        place = lambda t: left + (right - left) * t / 10
        level = lambda v: bottom - (bottom - top) * v
        tasks = ((0.7, 1.0, 1.0), (2.4, 2.7, 1.0), (4.3, 7.4, 1.0))
        for start, end, high in tasks:
            paint.fill(rounded(place(start), level(high), place(end) - place(start),
                               bottom - level(high), 3), fade(paint.ink, 0.16))
        base, turbo = 0.62, 0.97
        if self.method == "kernel":
            steps = [(0, 0.1)]
            for start, end, _high in tasks:
                steps += [(start + 0.05, turbo), (end + 0.08, 0.1)]
        else:
            steps = [(0, 0.1), (0.75, base), (1.08, 0.1), (2.45, base), (2.78, 0.1),
                     (4.35, base), (6, turbo), (7.48, 0.1)]
            for look in range(0, 11, 2):
                paint.line(place(look), top - 6, place(look), bottom,
                           fade(paint.ink, 0.35), 1, [3, 4])
                paint.icon("acfm-overview-symbolic", max(8, min(width - 8, place(look))),
                           top - 18, 13, paint.dim)
        path = Gsk.PathBuilder.new()
        path.move_to(place(0), level(steps[0][1]))
        before = steps[0][1]
        for at, value in steps[1:]:
            path.line_to(place(at), level(before))
            path.line_to(place(at) + 2, level(value))
            before = value
        path.line_to(place(10), level(before))
        paint.stroke(path.to_path(), 2.6, paint.accent)
        paint.line(left, bottom, right, bottom, fade(paint.ink, 0.3))
        x = left
        for text, color in ((_("work"), fade(paint.ink, 0.35)), (_("speed"), paint.accent)):
            paint.dot(x + 5, height - 9, 4, color)
            x += 26 + paint.text(text, x + 14, height - 16, 8.5, paint.dim)[0]


class TurboTrace(Canvas):
    """Load of the last minutes, and below it when turbo was allowed."""

    __gtype_name__ = "AcfmTurboTrace"
    POINTS = 90

    def __init__(self):
        super().__init__(height=150, min_width=300)
        self.rows, self.time, self.watching = deque(maxlen=self.POINTS), None, False

    def replace(self, rows):
        self.rows.clear()
        self.time = None
        for row in rows:
            self.add(row)

    def add(self, row):
        if row["time"] == self.time or "turbo" not in row:
            return
        self.time = row["time"]
        self.rows.append((row["load"] or 0, row["turbo"]))
        self.queue_draw()
        self.describe(f"{_('CPU load')}: {labels.percent(row['load'])}, "
                      f"{_('Turbo boost')}: {labels.on_off(row['turbo'])}")

    def draw(self, paint, width, height):
        if not self.rows:
            return
        left, right, top, bottom = min(190, width * 0.3), width - 16, 10, height - 46
        step = (right - left) / (self.POINTS - 1)
        level = lambda load: bottom - (bottom - top) * load / 100
        load, turbo = self.rows[-1]
        paint.text(_("CPU load"), 14, top, 9.5, paint.dim, 500, width=left - 60)
        paint.text(labels.percent(load), 14, top + 16, 16, paint.ink)
        paint.text(_("Turbo boost"), 14, height - 34, 9.5, paint.dim, 500, width=left - 60)
        for value in (0, 50, 100):
            paint.line(left, level(value), right, level(value),
                       fade(paint.ink, 0.3 if value == 0 else 0.11))
            paint.text(f"{value} %" if value == 100 else str(value), left - 9,
                       level(value) - 6.5 * paint.text_scale, 8.5, paint.dim, 400, 1)
        start = self.POINTS - len(self.rows)
        points = [(left + (start + i) * step, level(v)) for i, (v, _t) in enumerate(self.rows)]
        if len(points) > 1:
            area = box(left, top, right - left, bottom - top)
            paint.fill_gradient(smooth(points, bottom), area, (left, top), (left, bottom),
                                [(0, fade(paint.accent, 0.38)), (1, fade(paint.accent, 0.06))])
            paint.stroke(smooth(points), 2.2, paint.accent)
        if self.watching:
            y = level(20)
            paint.line(left, y, right, y, heat(0.68), 1.4, [5, 4])
            paint.text(_("turbo from here"), left + 6, y - 16 * paint.text_scale, 8.5,
                       paint.ink, 500)
        y = height - 36
        paint.to.push_fill(rounded(left, y, right - left, 20, 5), Gsk.FillRule.WINDING)
        paint.to.append_color(fade(paint.ink, 0.07), box(left, y, right - left, 20))
        for index, (_load, on) in enumerate(self.rows, start):
            if on is not None:
                paint.to.append_color(heat(0.72) if on else fade(paint.ink, 0.10),
                                      box(left + (index - 0.5) * step, y, step + 0.6, 20))
        paint.to.pop()
        paint.text(labels.on_off(turbo), left + 8, y + 2, 9, paint.ink, 600)


class CompareChart(Canvas):
    """Both ways side by side in four measured values."""

    __gtype_name__ = "AcfmCompareChart"

    def __init__(self):
        super().__init__(height=290, min_width=300)
        self.results, self.running, self.part = {}, None, 0

    def update(self, results, running, part):
        self.results, self.running, self.part = dict(results), running, part
        self.queue_draw()

    def draw(self, paint, width, height):
        colors = {"kernel": paint.accent, "watch": heat(0.68)}
        names = {"kernel": _("The processor decides itself"), "watch": _("The program watches turbo")}
        x = 14
        for name in colors:
            paint.dot(x + 6, 14, 6, colors[name])
            x += 44 + paint.text(names[name], x + 18, 4, 11, paint.ink,
                                 700 if name == self.running else 500)[0]
        if self.running:
            paint.text(labels.percent(100 * self.part), width - 14, 4, 11, paint.ink, 600, 1)
        label = min(250, width * 0.4)
        rows = (
            (_("Short task"), _("less is better"), "answer_ms", 1, _("ms")),
            (_("Long work"), _("more is better"), "work", 1, _("tasks/s")),
            (_("Energy for the same work"), _("less is better"), "millijoules", 1, _("mJ")),
            (_("Highest temperature"), _("less is better"), "degrees", 0, "°C"),
        )
        for index, (title, note, key, digits, unit) in enumerate(rows):
            top = 44 + index * 62
            paint.text(title, 14, top, 10.5, paint.ink, 500, width=label - 20)
            paint.text(note, 14, top + 17 * paint.text_scale, 8.5, paint.dim)
            values = {n: getattr(r, key) for n, r in self.results.items()}
            most = max((v for v in values.values() if v), default=0)
            for line, name in enumerate(colors):
                y, left, right = top + line * 22, label, width - 132
                paint.fill(rounded(left, y, right - left, 16, 6), fade(paint.ink, 0.08))
                value = values.get(name)
                if value and most:
                    paint.fill(rounded(left, y, max(12, (right - left) * value / most), 16, 6),
                               colors[name])
                text = f"{value:.{digits}f} {unit}" if value else labels.NO_DATA
                paint.text(text, width - 14, y - 1, 10, paint.ink, 500, 1)


def fan_pace(turns, laptop=False):
    """Turns per second on the screen. The real speed would only flicker, and the
    many blades of a laptop fan would seem to turn backwards."""
    if not turns:
        return 0.0
    return max(0.12, min(1.0, turns / 4000)) if laptop else max(0.2, min(2.2, turns / 1500))


BLADES = 23  # A laptop fan has many. More of them would flicker.


def fan_turns(sample):
    """For the picture only: a percentage has no turns, so 100 % counts as 4500."""
    part = sample.get("fan_percent")
    return sample["fan"] if part is None else part * 45


def draw_blower(canvas, paint, name, cx, cy, size, color):
    """The flat fan of a laptop: it takes air from above and blows it sideways
    through fins, which a copper pipe heats."""
    unit = size / 144
    x, y = (lambda v: cx + v * unit), (lambda v: cy + v * unit)
    metal = [(0, rgba("#f0b48c")), (0.45, rgba("#c9774a")), (1, rgba("#8f4c2b"))]
    # The case, open to the fins at the top.
    middle, low, side = x(-10), y(10), 56 * unit
    case = Gsk.PathBuilder.new()
    case.move_to(middle - side, y(-50))
    case.line_to(middle - side, low)
    case.svg_arc_to(side, side, 0, True, False, middle + side, low)
    case.line_to(middle + side, y(-50))
    case.close()
    case = case.to_path()
    for dx, dy in ((-60, 58), (40, 58)):  # Ears with screws
        paint.dot(x(dx), y(dy), 8 * unit, fade(paint.ink, 0.16))
        paint.dot(x(dx), y(dy), 3.4 * unit, fade(paint.ink, 0.4))
    paint.fill(case, fade(paint.ink, 0.10))
    paint.stroke(case, max(1, 2 * unit), fade(paint.ink, 0.30))
    paint.dot(middle, low, 49 * unit, fade(paint.ink, 0.10))
    # Fins, and the pipe that lies on them and goes on to the processor.
    for index in range(29):
        at = x(-66) + index * 4 * unit
        paint.line(at, y(-70), at, y(-50), fade(paint.ink, 0.42), max(0.8, 1.5 * unit))
    pipe = Gsk.PathBuilder.new()
    pipe.move_to(x(-62), y(-60))
    pipe.line_to(x(48), y(-60))
    pipe.svg_arc_to(14 * unit, 14 * unit, 0, False, True, x(62), y(-46))
    pipe.line_to(x(62), y(34))
    paint.stroke_gradient(pipe.to_path(), 10 * unit, box(x(-72), y(-72), 146 * unit, 146 * unit),
                          (x(-60), y(-66)), (x(66), y(-10)), metal)
    plate = rounded(x(52), y(28), 20 * unit, 34 * unit, 4 * unit)
    paint.fill_gradient(plate, box(x(52), y(28), 20 * unit, 34 * unit),
                        (x(52), y(28)), (x(72), y(62)), metal)
    for dy in (34, 56):
        paint.dot(x(62), y(dy), 2 * unit, rgba("#5b2f1a"))
    blades = type(paint)(canvas, Gtk.Snapshot())
    for index in range(BLADES):
        start = index * math.tau / BLADES
        at = lambda r, a: (r * unit * math.cos(a), r * unit * math.sin(a))
        blade = Gsk.PathBuilder.new()
        blade.move_to(*at(22, start))
        blade.quad_to(*at(35, start + 0.04), *at(46, start + 0.36))
        blades.stroke(blade.to_path(), 3.6 * unit, fade(color, 0.55 + 0.3 * (index % 3 == 0)))
    blades.stroke(arc(0, 0, 46 * unit, 0, 1), max(0.8, 1.2 * unit), fade(color, 0.5))
    blades.dot(0, 0, 23 * unit, color)
    light = WHITE if paint.dark else rgba("#202024")
    blades.stroke(arc(0, 0, 15 * unit, 0.05, 0.62), 2 * unit, fade(light, 0.35))
    blades.dot(0, 0, 5 * unit, fade(light, 0.55))
    canvas.rotors.append((name, middle, low, blades.to.to_node()))


def draw_fan(canvas, paint, name, cx, cy, size, color, laptop=False):
    """Draws the frame, and hands the blades to the canvas that turns them."""
    if laptop:
        draw_blower(canvas, paint, name, cx, cy, size, color)
        return
    unit = size / 144
    frame = rounded(cx - size / 2, cy - size / 2, size, size, 26 * unit)
    paint.fill(frame, fade(paint.ink, 0.08))
    paint.stroke(frame, max(1, 2 * unit), fade(paint.ink, 0.28))
    for dx in (-58, 58):
        for dy in (-58, 58):
            paint.dot(cx + dx * unit, cy + dy * unit, 4 * unit, fade(paint.ink, 0.3))
    blades = type(paint)(canvas, Gtk.Snapshot())
    for index in range(7):
        start = index * math.tau / 7
        at = lambda r, a: (r * unit * math.cos(a), r * unit * math.sin(a))
        blade = Gsk.PathBuilder.new()
        blade.move_to(*at(15, start))
        blade.cubic_to(*at(34, start - 0.10), *at(52, start + 0.10), *at(60, start + 0.38))
        blade.cubic_to(*at(62, start + 0.60), *at(56, start + 0.78), *at(50, start + 0.86))
        blade.cubic_to(*at(40, start + 0.62), *at(28, start + 0.52), *at(15, start + 0.62))
        blade.close()
        blades.fill(blade.to_path(), fade(color, 0.75))
    blades.dot(0, 0, 17 * unit, color)
    blades.dot(0, 0, 7 * unit, fade(WHITE if paint.dark else rgba("#202024"), 0.55))
    canvas.rotors.append((name, cx, cy, blades.to.to_node()))


class FanRow(Spinning):
    """The other fans that turn, side by side."""

    __gtype_name__ = "AcfmFanRow"
    CELL = 170

    def __init__(self):
        super().__init__(height=150, min_width=300)
        self.fans, self.laptop = [], False

    def height_for(self, width):
        return 150 * math.ceil(max(1, len(self.fans)) / max(1, int(width // self.CELL)))

    def update(self, fans, moving):
        """[(name, turns per minute for the picture, words)]"""
        if len(fans) != len(self.fans):
            self.queue_resize()
        self.fans = fans
        self.renew()
        self.spin({name: fan_pace(turns, self.laptop) if moving else 0 for name, turns, _text in fans})
        self.describe(", ".join(f"{name}: {text}" for name, _turns, text in fans))

    def draw(self, paint, width, height):
        columns = max(1, int(width // self.CELL))
        for index, (name, turns, text) in enumerate(self.fans):
            cx = 120 + self.CELL * (index % columns) if columns > 2 else (
                self.CELL * (index % columns + 0.5))
            cy = 52 + 150 * (index // columns)
            paint.glow(cx, cy, 66, 60, fade(paint.accent, min(0.3, turns / 9000)))
            draw_fan(self, paint, name, cx, cy, 88, paint.accent, self.laptop)
            paint.text(text, cx, cy + 49, 10.5, paint.ink, 600, 0.5)
            paint.text(name, cx, cy + 67, 9, paint.dim, 400, 0.5, self.CELL - 12)


class CoolingPicture(Spinning):
    """The fan, and the maker's modes from quiet to fast with ours below them."""

    __gtype_name__ = "AcfmCoolingPicture"
    MODES = ("power-saver", "balanced", "performance")

    def __init__(self):
        super().__init__(height=210, min_width=300)
        self.facts, self.snapshot = {}, None
        self.hottest, self.name = None, ""

    def height_for(self, width):
        return 210 if width >= 620 else 380 if self.facts.get("platform") else 330

    def update(self, snapshot):
        self.snapshot = snapshot
        now = snapshot["sample"]["temperature"]
        if now is not None:
            self.hottest = max(now, self.hottest or now)
        self.renew()
        # On battery it stands still: even small movements keep the screen awake.
        self.spin({"main": fan_pace(fan_turns(snapshot["sample"]), self.facts.get("laptop"))
                   if snapshot["sample"]["on_ac"] else 0})
        self.describe(f"{_('Fan')}: {labels.fan(snapshot['sample'])}, "
                      f"{labels.platform(snapshot['platform']['now'])}")

    def draw(self, paint, width, height):
        if not self.snapshot:
            return
        choices = self.facts.get("platform") or []
        tall = width < 620
        self._fan(paint, width / 2 if tall else 120, 88)
        left, top = (24, 215) if tall else (270, 30)
        if choices:
            self._scale(paint, left, width - 24, top, choices)
        else:
            self._room(paint, left, width - 24, top)

    def _room(self, paint, left, right, top):
        """How far the processor is from the heat where it has to slow down."""
        now = self.snapshot["sample"]["temperature"]
        if now is None:
            return
        guard = self.snapshot["guard"]["limit"]
        low, high = 20, max(self.facts.get("temp_critical") or 0, guard + 5)
        place = lambda value: left + (right - left) * max(
            0, min(1, (value - low) / (high - low)))
        paint.text(labels.degrees(now), left, top - 26, 22, paint.ink, 300)
        if now < guard:
            paint.text(_("{value} below the guard").format(
                value=labels.degrees(guard - now)), right, top - 10, 10, paint.dim, 400, 1)
        y = top + 48
        bar = rounded(left, y - 7, right - left, 14, 7)
        paint.fill_gradient(bar, box(left, y - 7, right - left, 14), (left, 0), (right, 0),
                            heat_stops(alpha=0.25))
        paint.fill_gradient(rounded(left, y - 7, max(14, place(now) - left), 14, 7),
                            box(left, y - 7, right - left, 14), (left, 0), (right, 0),
                            heat_stops())
        for value, title, above in ((guard, _("guard {value}"), False),
                                    (self.hottest, _("hottest so far {value}"), True)):
            x = place(value)
            paint.line(x, y - 13, x, y + 13, paint.ink, 2)
            # Near an edge the words lean to the inside.
            share = (x - left) / (right - left)
            align = 0 if share < 0.25 else 1 if share > 0.75 else 0.5
            paint.text(title.format(value=labels.degrees(value)), x,
                       y + (36 if above else 16), 9.5, paint.dim, 400, align)

    def _fan(self, paint, cx, cy):
        sample, has = self.snapshot["sample"], self.facts.get("has_fan")
        speed = fan_turns(sample)
        turning = bool(speed)
        color = paint.accent if turning else fade(paint.ink, 0.35)
        if turning:
            paint.glow(cx, cy, 105, 95, fade(paint.accent, min(0.34, speed / 9000)))
        draw_fan(self, paint, "main", cx, cy, 144, color, self.facts.get("laptop"))
        text = labels.fan(sample) if has else _("No fan sensor")
        paint.text(text, cx, cy + 82, 12, paint.ink if has else paint.dim, 600, 0.5)
        if has and self.name:
            paint.text(self.name, cx, cy + 102, 9, paint.dim, 400, 0.5)

    def _scale(self, paint, left, right, top, choices):
        now = self.snapshot["platform"]["now"]
        mode = self.snapshot["profile"].replace("-battery", "")
        paint.text(_("quieter and cooler"), left, top - 22, 9, paint.dim)
        paint.text(_("faster and louder"), right, top - 22, 9, paint.dim, 400, 1)
        step = (right - left) / len(choices)
        y = top + 34
        place = lambda index: left + step * (index + 0.5)
        paint.fill_gradient(rounded(left, y - 4, right - left, 8, 4),
                            box(left, y - 4, right - left, 8), (left, 0), (right, 0),
                            heat_stops(alpha=0.55, low=0.1, high=0.85))
        for index, name in enumerate(choices):
            x = place(index)
            color = heat(0.12 + 0.7 * (index + 0.5) / len(choices))
            if name == now:
                paint.glow(x, y, 44, 40, fade(color, 0.7))
                paint.dot(x, y, 17, color)
                paint.dot(x, y, 6, WHITE)
            else:
                paint.dot(x, y, 10, color)
            paint.text(labels.platform(name), x, y + 24, 11 if name == now else 10,
                       paint.ink if name == now else paint.dim,
                       700 if name == now else 500, 0.5, step - 6)
        # Which of our modes leads to which of them.
        match, used = self.facts.get("platform_match") or {}, {}
        for name in self.MODES:
            target = match.get(name)
            if target not in choices:
                continue
            x, level = place(choices.index(target)), used.get(target, 0)
            used[target] = level + 1
            cy = y + 72 + level * 30
            active = name == mode and target == now
            size = min(step - 6, 164)
            if level == 0:
                paint.line(x, y + 46, x, cy - 13, fade(paint.ink, 0.35), 1.4, [2, 4])
            paint.fill(rounded(x - size / 2, cy - 13, size, 26, 13),
                       fade(paint.accent, 0.9) if active else fade(paint.ink, 0.10))
            ink = (WHITE if not paint.dark else rgba("#101418")) if active else paint.ink
            paint.text(labels.profile(name), x, cy - 8 * paint.text_scale, 9, ink,
                       600 if active else 500, 0.5, size - 10)


class TestDial(Canvas):
    """The stress test: time left, heat, and how far the stop point is."""

    __gtype_name__ = "AcfmTestDial"

    def __init__(self):
        super().__init__(height=270, min_width=260)
        self.lines = ("", "", "")
        self.trace = []

    def update(self, part, temperature, stop, lines, trace=None):
        self.lines = lines
        self.trace = trace or []
        self.show(part=part, temperature=temperature, stop=stop)
        self.describe(" ".join(lines))

    def draw(self, paint, width, height):
        now = self.values
        if not now:
            return
        radius = 104
        cx, cy = width / 2, height / 2
        warm = warmth(now["temperature"], now["stop"])
        if self.trace:
            paint.glow(cx, cy, radius * 1.45, radius * 1.3, heat(0.3 + 0.7 * warm, 0.35))
        # The heat scale is the ring; the needle on it is the temperature.
        start, span = 0.625, 0.75
        around = box(cx - radius - 12, cy - radius - 12, 2 * radius + 24, 2 * radius + 24)
        paint.to.push_opacity(0.30)
        paint.stroke_gradient(arc(cx, cy, radius, start, start + span), 14, around,
                              (cx - radius, cy), (cx + radius, cy), heat_stops(low=0.2))
        paint.to.pop()
        if now["temperature"] is not None:
            paint.stroke_gradient(
                arc(cx, cy, radius, start, start + span * max(0.01, warm)), 14, around,
                (cx - radius, cy), (cx + radius, cy), heat_stops(low=0.2))
        if now["part"]:
            paint.stroke(arc(cx, cy, radius - 16, start, start + span * now["part"]), 3,
                         paint.accent)
        big, middle, small = self.lines
        paint.text(big, cx, cy - 38, 29, paint.ink, 300, 0.5)
        paint.text(middle, cx, cy + 14, 11, paint.ink, 500, 0.5, radius * 1.6)
        paint.text(small, cx, cy + 36, 9.5, paint.dim, 400, 0.5, radius * 1.4)
        side = radius * math.sin(0.125 * math.tau)
        paint.text(labels.degrees(COLD), cx - side, cy + side + 14, 9, paint.dim, 400, 0.5)
        paint.text(labels.degrees(now["stop"]), cx + side, cy + side + 14, 9, paint.dim,
                   400, 0.5)


class StackBar(Canvas):
    """A whole and its parts, with the names below."""

    __gtype_name__ = "AcfmStackBar"
    TONES = ("#ee6a35", "#4a8fe0", "#8a63d2", "#2fb58a", "#8a90a0", "#d9a441", "#c2538f",
             "#5fa8b8", "#7b8a4f")
    CELL = 178

    def __init__(self):
        super().__init__(height=110, min_width=300)
        self.parts, self.lines = [], 1

    def _per_line(self, width):
        return max(1, int((width - 28) // self.CELL))

    def height_for(self, width):
        return 52 + 44 * math.ceil(max(1, len(self.parts)) / self._per_line(width))

    def update(self, parts):
        """[(name, value, text)]"""
        if len(parts) != len(self.parts):
            self.queue_resize()
        self.parts = parts
        self.show(values={name: float(value) for name, value, _text in parts})
        self.describe(", ".join(f"{name}: {text}" for name, _v, text in parts))

    def draw(self, paint, width, height):
        values = self.values.get("values") or {}
        whole = sum(values.get(name, 0) for name, _v, _t in self.parts)
        if whole <= 0:
            return
        left, right = 14, width - 14
        bar = rounded(left, 4, right - left, 30, 9)
        paint.fill(bar, fade(paint.ink, 0.08))
        paint.to.push_fill(bar, Gsk.FillRule.WINDING)
        x = left
        for index, (name, _value, _text) in enumerate(self.parts):
            color = rgba(self.TONES[index % len(self.TONES)])
            wide = (right - left) * values.get(name, 0) / whole
            paint.gradient(box(x, 4, max(0, wide - 1.5), 30), (0, 4), (0, 34),
                           [(0, mix(color, WHITE, 0.16)), (1, color)])
            x += wide
        paint.to.pop()
        per_line = self._per_line(width)
        for index, (name, _value, text) in enumerate(self.parts):
            x, y = left + self.CELL * (index % per_line), 46 + 44 * (index // per_line)
            paint.dot(x + 5, y + 10, 5, rgba(self.TONES[index % len(self.TONES)]))
            paint.text(text, x + 18, y - 1, 12, paint.ink, 600)
            paint.text(name, x + 18, y + 18, 9, paint.dim, 400, 0, self.CELL - 26)


class SearchPicture(Canvas):
    """The drivers that a search tries, one after the other, and what came out."""

    __gtype_name__ = "AcfmSearchPicture"
    CELL, ROW = 92, 104

    def __init__(self):
        super().__init__(height=self.ROW, min_width=280)
        self.search = None

    def height_for(self, width):
        count = len(self.search["drivers"]) if self.search else 1
        return self.ROW * math.ceil(count / max(1, int(width // self.CELL)))

    def update(self, search):
        if search == self.search:
            return
        if not self.search or len(search["drivers"]) != len(self.search["drivers"]):
            self.queue_resize()
        self.search = search
        self.describe(", ".join(search["found"]))
        self.queue_draw()

    def draw(self, paint, width, height):
        if not self.search:
            return
        names, step = self.search["drivers"], self.search["step"]
        columns = max(1, min(len(names), int(width // self.CELL)))
        cell = min(width / columns, 130)
        left = (width - cell * columns) / 2
        green, red = rgba("#2ec27e"), rgba("#e01b24")
        now_or_tried = lambda n: n in self.search["tried"] or (
            self.search["running"] and n == names[min(step, len(names) - 1)])
        place = lambda i: (left + cell * (i % columns + 0.5), 34 + self.ROW * (i // columns))
        for index, name in enumerate(names):
            x, y = place(index)
            if (index + 1) % columns and index + 1 < len(names):
                paint.line(x + 24, y, x + cell - 24, y,
                           fade(paint.accent, 0.7) if names[index] in self.search["tried"]
                           and (now_or_tried(names[index + 1])) else paint.faint, 2)
            now = self.search["running"] and index == step
            found, failed = name in self.search["found"], name in self.search["failed"]
            color = green if found else red if failed else paint.accent
            if now or found or failed:
                paint.glow(x, y, 44, 44, fade(color, 0.45))
                paint.dot(x, y, 20, fade(color, 0.28 if now else 1))
                paint.icon("emblem-ok-symbolic" if found else "window-close-symbolic"
                           if failed else "system-search-symbolic", x, y, 18,
                           paint.ink if now else rgba("#ffffff"))
            else:
                paint.dot(x, y, 20, paint.faint)
                if name in self.search["tried"]:  # Nothing of this kind here
                    paint.line(x - 6, y, x + 6, y, paint.dim, 2)
            strong = now or found or failed
            paint.text(labels.driver_maker(name), x, y + 27, 9.5,
                       paint.ink if strong else paint.dim, 600 if strong else 400, 0.5,
                       cell - 6)
            paint.text(name, x, y + 43, 7.5, paint.dim, 400, 0.5, cell - 4)
