"""Pictures of profiles: a day as two rings, and what changes from now to then."""
import time
from gettext import gettext as _

from gi.repository import Gsk, Gtk

from ..core.schedule import day_runs
from . import labels, profile_words
from .art import (Canvas, Living, WHITE_TEXT, arc, fade, heat, mix, mode_color, rgba, rounded)

ICONS = {"auto": "acfm-auto-symbolic", "power-saver": "power-profile-power-saver-symbolic",
         "balanced": "power-profile-balanced-symbolic",
         "performance": "power-profile-performance-symbolic"}
RING_WIDTH = 0.17   # Of the radius
INNER = 0.74
WARN = "#e5a50a"


def draw_rings(paint, settings, cx, cy, radius, battery=True, hours=True):
    """Midnight on top. Outside on mains, inside on battery."""
    width = radius * RING_WIDTH
    for on_ac, r in ((True, radius), (False, radius * INNER)):
        if not on_ac and not battery:
            continue
        paint.stroke(arc(cx, cy, r, 0, 1), width, fade(paint.ink, 0.07))
        runs = day_runs(settings, on_ac)
        for start, end, mode in runs:
            color = mode_color(paint, mode)
            if len(runs) == 1:
                paint.stroke(arc(cx, cy, r, 0, 1), width, color)
                continue
            gap = 0.5 * width / (6.283 * r) + 0.006  # Round ends need room.
            if end - start > 2 * gap * 1440:
                paint.stroke(arc(cx, cy, r, start / 1440 + gap, end / 1440 - gap), width, color)
    if hours:
        away = radius + width / 2 + 11
        for text, dx, dy in (("0", 0, -1), ("6", 1, 0), ("12", 0, 1), ("18", -1, 0)):
            paint.text(text, cx + dx * away, cy + dy * away - 7 * paint.text_scale, 8.5,
                       paint.dim, 400, 0.5)
    size = radius * 0.62
    paint.icon(ICONS[settings["mode"]], cx, cy, size, paint.ink)


def chips(settings, facts):
    """[(key, icon, text)]: what the rings cannot show."""
    guard = (_("off") if not settings["guard"] else labels.degrees(settings["guard_limit"])
             if settings["guard_limit"] else _("on"))
    found = [("max_percent", "acfm-processor-symbolic",
              _("up to {value} %").format(value=" / ".join(map(str, dict.fromkeys((
                  settings["max_percent"], settings["battery_percent"]
                  if facts.get("laptop") and settings["battery_percent"]
                  else settings["max_percent"])))))),
             ("turbo", "acfm-turbo-symbolic",
              profile_words.value("turbo", "auto") if settings["turbo"] == "auto"
              else labels.on_off(settings["turbo"] == "on")),
             ("guard", "acfm-automation-symbolic", guard)]
    if facts.get("charge"):
        found.append(("charge_limit", "battery-good-symbolic",
                      profile_words.value("charge_limit", settings["charge_limit"])))
    else:
        found.append(("app_rules", "acfm-tools-symbolic",
                      _("{count} programs").format(count=len(settings["apps"]))
                      if settings["app_rules"] else _("no programs")))
    return found


TOGETHER = {"max_percent": {"max_percent", "battery_percent"},
            "guard": {"guard", "guard_limit"}, "app_rules": {"app_rules", "apps"}}


def draw_chips(paint, settings, facts, left, top, width, changed=()):
    """Four facts in two columns. The changed ones have a coloured frame."""
    cell, height = (width - 10) / 2, 32
    for index, (key, icon, text) in enumerate(chips(settings, facts)):
        x, y = left + (index % 2) * (cell + 10), top + (index // 2) * (height + 8)
        new = bool(TOGETHER.get(key, {key}) & set(changed))
        shape = rounded(x, y, cell, height, 9)
        paint.fill(shape, fade(paint.accent, 0.2) if new else fade(paint.ink, 0.06))
        if new:
            paint.stroke(shape, 1.6, paint.accent)
        color = heat(0.7) if key == "guard" and not settings["guard"] else (
            paint.accent if new else paint.dim)
        paint.icon(icon, x + 17, y + height / 2, 15, color)
        paint.text(text, x + 31, y + height / 2 - 8.5 * paint.text_scale, 9.5,
                   paint.ink if new else paint.dim, 600 if new else 400, 0, cell - 37)


class ProfilePicture(Canvas):
    """A profile at a glance."""

    __gtype_name__ = "AcfmProfilePicture"

    def __init__(self):
        super().__init__(height=214, min_width=210)
        self.settings, self.facts = None, {}

    def do_measure(self, orientation, for_size):
        return (210, 230, -1, -1) if orientation == Gtk.Orientation.HORIZONTAL else (
            Canvas.do_measure(self, orientation, for_size))

    def update(self, settings, facts):
        if (settings, facts) != (self.settings, self.facts):
            self.settings, self.facts = settings, facts
            self.queue_draw()

    def draw(self, paint, width, height):
        if self.settings:
            draw_rings(paint, self.settings, width / 2, 68, 52, self.facts.get("laptop", True),
                       False)
            draw_chips(paint, self.settings, self.facts, 0, 138, width)


class Legend(Canvas):
    """What the colours of the rings mean."""

    __gtype_name__ = "AcfmModeLegend"

    def __init__(self):
        super().__init__(height=22, min_width=280)
        self.describe("")

    def draw(self, paint, width, height):
        names = ("power-saver", "balanced", "performance")
        total, sizes = 0, []
        for name in names:  # Measured on a sheet that is thrown away.
            size = type(paint)(self, Gtk.Snapshot()).text(labels.profile(name), 0, 0, 9.5)[0]
            sizes.append(size)
            total += size + 40
        x = (width - total + 22) / 2
        for name, size in zip(names, sizes):
            paint.dot(x + 5, height / 2, 5, mode_color(paint, name))
            paint.text(labels.profile(name), x + 17, height / 2 - 8.5 * paint.text_scale, 9.5,
                       paint.dim)
            x += size + 40


class BeforeAfter(Living):
    """The settings of now on the left, those of the profile on the right."""

    __gtype_name__ = "AcfmBeforeAfter"

    def __init__(self):
        super().__init__(height=346, min_width=300)
        self.sides, self.facts, self.changed = None, {}, ()

    def height_for(self, width):
        return 346 if width >= 620 else 700

    def update(self, before, after, facts, changed):
        self.sides, self.facts, self.changed = (before, after), facts, set(changed)
        self.live({"flow": 0.7 if changed else 0})
        words = lambda settings: ", ".join(text for _k, _i, text in chips(settings, facts))
        self.describe(f"{_('Now')}: {words(before)}. {_('With the profile')}: {words(after)}")
        self.queue_draw()

    def draw(self, paint, width, height):
        if not self.sides:
            return
        wide = width >= 620
        side = (width - 96) / 2 if wide else width - 8
        side = min(side, 380)
        places = (((width / 2 - 48 - side, 0), (width / 2 + 48, 0)) if wide else
                  (((width - side) / 2, 0), ((width - side) / 2, 366)))
        radius = 72
        for index, ((x, y), settings) in enumerate(zip(places, self.sides)):
            shape = rounded(x, y + 26, side, 310, 16)
            paint.fill(shape, fade(paint.ink, 0.04))
            if index and self.changed:
                paint.stroke(shape, 1.6, fade(paint.accent, 0.6))
            paint.text(_("With the profile") if index else _("Now"), x + side / 2, y, 11.5,
                       paint.ink if index else paint.dim, 700, 0.5)
            draw_rings(paint, settings, x + side / 2, y + 142, radius,
                       self.facts.get("laptop", True))
            draw_chips(paint, settings, self.facts, x + 14, y + 254, side - 28,
                       self.changed if index else ())
        ends = ((width / 2 - 36, 168, width / 2 + 36, 168) if wide else
                (width / 2, 338, width / 2, 364))
        self._arrow(paint, *ends)

    def _arrow(self, paint, x0, y0, x1, y1):
        color = paint.accent if self.changed else fade(paint.ink, 0.25)
        paint.line(x0, y0, x1, y1, fade(color, 0.3), 5)
        head = Gsk.PathBuilder.new()
        dx, dy = (8, 0) if y0 == y1 else (0, 8)
        head.move_to(x1 - dx - dy, y1 - dy - dx)
        head.line_to(x1, y1)
        head.line_to(x1 - dx + dy, y1 - dy + dx)
        paint.stroke(head.to_path(), 5, color)
        if not self.changed:
            return

        def flow(now):
            for index in range(3):
                part = (self.way("flow") + index / 3) % 1
                now.dot(x0 + (x1 - x0) * part, y0 + (y1 - y0) * part, 3.4,
                        fade(color, min(1, 4 * part, 4 * (1 - part))))

        self.moving(paint, flow)


class ChangePicture(Canvas):
    """One setting: how it is, and how it would be."""

    __gtype_name__ = "AcfmChangePicture"

    def __init__(self, change):
        rows = 2 if change.key == "apps" else 1
        super().__init__(height=54 if change.key == "schedule" else 38 * rows, min_width=280)
        self.change = change
        self.describe(f"{profile_words.title(change.key)}: "
                      f"{profile_words.value(change.key, change.before)} → "
                      f"{profile_words.value(change.key, change.after)}")

    def draw(self, paint, width, height):
        half = (width - 48) / 2
        for new, x in ((False, 0), (True, half + 48)):
            paint.to.push_opacity(1 if new else 0.62)
            draw_value(paint, self.change.key,
                       self.change.after if new else self.change.before,
                       self.change.before if new else None, x, half, height)
            paint.to.pop()
        middle = width / 2
        color = rgba(WARN) if self.change.risk else paint.accent
        paint.line(middle - 9, height / 2, middle + 9, height / 2, color, 2.4)
        paint.line(middle + 3, height / 2 - 6, middle + 9, height / 2, color, 2.4)
        paint.line(middle + 3, height / 2 + 6, middle + 9, height / 2, color, 2.4)


def _pill(paint, text, icon, color, x, width, y):
    ink = WHITE_TEXT if color.alpha > 0.5 and _dark(color) else (
        rgba("#17181c") if color.alpha > 0.5 else paint.ink)
    paint.fill(rounded(x, y - 15, width, 30, 15), color)
    if icon:
        paint.icon(icon, x + 19, y, 16, ink)
    paint.text(text, x + (34 if icon else 14), y - 9 * paint.text_scale, 10.5, ink, 600, 0,
               width - (44 if icon else 24))


def _dark(color):
    return 0.299 * color.red + 0.587 * color.green + 0.114 * color.blue < 0.6


def _bar(paint, x, y, width, part, mark, text, color):
    room = 92
    end = width - room
    paint.fill(rounded(x, y - 5, end, 10, 5), fade(paint.ink, 0.12))
    paint.fill(rounded(x, y - 5, max(10, end * part), 10, 5), color)
    if mark is not None:
        paint.line(x + end * mark, y - 11, x + end * mark, y + 11, paint.ink, 2)
    paint.text(text, x + end + 12, y - 9 * paint.text_scale, 10.5, paint.ink, 600, 0, room - 12)


def draw_value(paint, key, value, old, x, width, height):
    """old: the present value, marked on the scale of the new one."""
    y, text = height / 2, profile_words.value(key, value)
    if key in ("mode", "ac_profile", "battery_profile"):
        color = mode_color(paint, value) if value != "auto" else fade(paint.ink, 0.12)
        _pill(paint, text, ICONS[value], color, x, min(width, 230), y)
    elif key in ("guard", "app_rules", "quick"):
        paint.fill(rounded(x, y - 12, 44, 24, 12), paint.accent if value
                   else fade(paint.ink, 0.2))
        paint.dot(x + (32 if value else 12), y, 9, WHITE_TEXT)
        paint.text(text, x + 56, y - 9 * paint.text_scale, 10.5, paint.ink, 600)
    elif key == "max_percent" or key == "battery_percent" and value:
        _bar(paint, x, y, width, value / 100, old / 100 if old else None, text, paint.accent)
    elif key == "low_percent" and value:
        _bar(paint, x, y, width, value / 100, old / 100 if old else None, text,
             mode_color(paint, "power-saver"))
    elif key == "charge_limit":
        _bar(paint, x, y, width, (value or 100) / 100, (old or 100) / 100
             if old is not None else None, labels.percent(value or 100), mix(paint.accent, rgba("#33b36b"), 0.7))
    elif key == "guard_limit" and value:
        part = lambda degrees: (degrees - 40) / 70
        _bar(paint, x, y, width, part(value), part(old) if old else None, text,
             heat(part(value)))
    elif key == "schedule":
        day = _telling_day(value, old)
        left, right = x + 4, x + width - 4
        for hour in range(0, 25, 6):
            at = left + (right - left) * hour / 24
            paint.text(str(hour), at, height - 15, 8, paint.dim, 400, 0.5)
        paint.fill(rounded(left, 8, right - left, 22, 6), fade(paint.ink, 0.1))
        base = {"mode": "auto", "ac_profile": "", "battery_profile": "", "schedule": value}
        for start, end, mode in day_runs(base, True, day):
            if mode:
                paint.fill(rounded(left + (right - left) * start / 1440, 8,
                                   (right - left) * (end - start) / 1440, 22, 6),
                           mode_color(paint, mode))
        if not any(rule["on"] for rule in value):
            paint.text(text, x + width / 2, 19 - 9 * paint.text_scale, 10, paint.dim, 400, 0.5)
    elif key == "apps":
        _words(paint, value, old, x, width)
    elif key == "alerts":
        for name, icon in (("hot", "dialog-warning-symbolic"), ("fan", "acfm-fan-symbolic"),
                           ("drain", "battery-low-symbolic")):
            on = value[name]
            paint.dot(x + 16, y, 16, fade(paint.accent if on else paint.ink, 0.2 if on
                                          else 0.06))
            paint.icon(icon, x + 16, y, 16, paint.accent if on else fade(paint.ink, 0.35))
            if not on:
                paint.line(x + 7, y + 9, x + 25, y - 9, fade(paint.ink, 0.5), 2)
            x += 42
    else:
        _pill(paint, text, None, fade(paint.ink, 0.12), x, min(width, 230), y)


def _telling_day(value, old):
    """A day on which the schedule does something, so that the strip is not empty."""
    days = {day for rule in [*value, *(old or ())] if rule["on"] for day in rule["days"]}
    today = time.localtime().tm_wday
    return today if today in days or not days else min(days)


def _words(paint, names, old, x, width):
    """The programs in up to two lines; new ones are bright."""
    placed, at, line = [], x, 0
    for name in names or [_("None")]:
        length = min(width, 18 + 7.4 * paint.text_scale * min(len(name), 16))
        if at + length > x + width and at > x:
            at, line = x, line + 1
        if line > 1:
            break
        placed.append((name, at, line, length))
        at += length + 6
    hidden = len(names) - len(placed) if names else 0
    if hidden:
        while placed[-1][1] + placed[-1][3] + 40 > x + width and placed[-1][1] > x:
            placed.pop()
            hidden += 1
        paint.text(f"+{hidden}", placed[-1][1] + placed[-1][3] + 8, 48, 10, paint.dim, 600)
    for name, at, line, length in placed:
        y, new = 4 + 38 * line, old is not None and name not in old
        paint.fill(rounded(at, y, length, 28, 9), fade(paint.accent, 0.25) if new
                   else fade(paint.ink, 0.08))
        paint.text(name, at + length / 2, y + 14 - 8.5 * paint.text_scale, 9.5,
                   paint.ink, 600 if new else 400, 0.5, length - 10)
