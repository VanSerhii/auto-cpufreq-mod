"""Pictures of the settings: what each choice looks like, with the real readings."""
from gettext import gettext as _

from gi.repository import Gdk, Gsk, Gtk

from . import labels
from .art import WHITE_TEXT, Canvas, box, fade, heat, rgba, rounded, smooth

SHOWN = (("panel_freq", "frequency"), ("panel_temp", "temperature"), ("panel_power", "power"),
         ("panel_load", "load"), ("panel_battery", "battery"))


class Knob(Canvas):
    """The coloured sign of a topic."""

    __gtype_name__ = "AcfmKnob"

    def __init__(self, icon, color, size=32):
        super().__init__(height=size, min_width=size, valign=Gtk.Align.CENTER)
        self.icon, self.color, self.size = icon, rgba(color), size
        self.set_hexpand(False)
        self.set_accessible_role(Gtk.AccessibleRole.PRESENTATION)

    def do_measure(self, orientation, for_size):
        return self.size, self.size, -1, -1

    def draw(self, paint, width, height):
        paint.fill(rounded(0, 0, width, height, width * 0.28), self.color)
        paint.icon(self.icon, width / 2, height / 2, width * 0.52, WHITE_TEXT)


def desktop(paint, width, height, radius=14):
    """What lies behind the windows, so that opacity can be seen."""
    area = rounded(0, 0, width, height, radius)
    paint.fill_gradient(area, box(0, 0, width, height), (0, 0), (width, height), [
        (0, rgba("#3b1c5a")), (0.55, rgba("#a33a5b")), (1, rgba("#f08a4b"))])
    paint.to.push_fill(area, Gsk.FillRule.WINDING)
    for x, y, r in ((0.16, 0.9, 70), (0.86, 0.2, 60), (0.62, 1.0, 90)):
        paint.dot(width * x, height * y, r, fade(rgba("#ffffff"), 0.09))
    paint.to.pop()


def readings(snapshot):
    """{name: short text} as in the widget."""
    sample = (snapshot or {}).get("sample") or {}
    speeds = list((sample.get("core_khz") or {}).values())
    batteries = sample.get("batteries") or []
    found = {}
    if speeds:
        found["frequency"] = f"{sum(speeds) / len(speeds) / 1e6:.1f} " + _("GHz")
    if sample.get("temperature") is not None:
        found["temperature"] = labels.degrees(sample["temperature"])
    if sample.get("power") is not None:
        found["power"] = f"{sample['power']:.0f} " + _("W")
    if sample.get("load") is not None:
        found["load"] = labels.percent(round(sample["load"]))
    if batteries and batteries[0].get("percent") is not None:
        found["battery"] = labels.percent(round(batteries[0]["percent"]))
    return found


class LookPicture(Canvas):
    """The window in small, in the colours and with the opacity of now."""

    __gtype_name__ = "AcfmLookPicture"

    def __init__(self):
        super().__init__(height=190, min_width=260)
        self.opacity, self.snapshot = 100, None

    def update(self, opacity, snapshot):
        self.opacity, self.snapshot = opacity, snapshot
        self.queue_draw()

    def draw(self, paint, width, height):
        desktop(paint, width, height)
        w, h = min(330, width - 40), height - 32
        x, y = (width - w) / 2, 16
        found, color = self.get_style_context().lookup_color("window_bg_color")
        color = color if found else rgba("#242428" if paint.dark else "#fafafb")
        solid = Gdk.RGBA()
        solid.red, solid.green, solid.blue, solid.alpha = color.red, color.green, color.blue, 1
        paint.fill(rounded(x, y, w, h, 12), fade(solid, self.opacity / 100))
        paint.text("auto-cpufreq mod", x + w / 2, y + 7, 8.5, paint.ink, 700, 0.5)
        paint.dot(x + w - 15, y + 15, 6, fade(paint.ink, 0.14))
        now = readings(self.snapshot)
        for index, (name, part) in enumerate((("temperature", 0.55), ("frequency", 0.7))):
            left = x + 14 + index * (w / 2)
            wide = w / 2 - 28
            paint.text(now.get(name, labels.NO_DATA), left, y + 32, 13, paint.ink, 300)
            paint.fill(rounded(left, y + 58, wide, 4, 2), fade(paint.ink, 0.14))
            paint.fill(rounded(left, y + 58, wide * part, 4, 2),
                       heat(part) if index == 0 else paint.accent)
        paint.fill(rounded(x + 14, y + 74, w - 28, 24, 12), fade(paint.ink, 0.09))
        paint.fill(rounded(x + 16, y + 76, (w - 28) / 4, 20, 10), paint.accent)
        paint.icon("acfm-auto-symbolic", x + 16 + (w - 28) / 8, y + 86, 12, WHITE_TEXT)
        for index in range(1, 4):
            paint.dot(x + 14 + (w - 28) * (index + 0.5) / 4, y + 86, 3, fade(paint.ink, 0.5))
        points = [(x + 14 + (w - 28) * i / 6, y + h - 14 - 26 * v) for i, v in enumerate(
            (0.2, 0.5, 0.35, 0.8, 0.6, 0.9, 0.7))]
        paint.stroke(smooth(points), 2, paint.accent)


class PacePicture(Canvas):
    """Half a minute with one mark for each reading."""

    __gtype_name__ = "AcfmPacePicture"

    SPAN = 30

    def __init__(self):
        super().__init__(height=150, min_width=260)
        self.seconds = 2

    def update(self, seconds):
        self.seconds = seconds
        self.describe(self.words())
        self.queue_draw()

    def words(self):
        return _("{count} readings in a minute").format(count=round(60 / self.seconds))

    def draw(self, paint, width, height):
        left, right, low, top = 18, width - 18, height - 34, 40
        shape = lambda t: 0.5 + 0.32 * ((t * 7919) % 13 / 13 - 0.5) + 0.3 * (
            ((t // 6) * 5) % 7 / 7 - 0.4)
        at = lambda t: (left + (right - left) * t / self.SPAN, low - (low - top) * shape(t))
        times = range(0, self.SPAN + 1, self.seconds)
        paint.text(self.words(), width / 2, 4, 11, paint.ink, 600, 0.5)
        paint.stroke(smooth([at(t) for t in times]), 2.4, paint.accent)
        for t in times:
            x, y = at(t)
            paint.line(x, y + 5, x, low, fade(paint.accent, 0.25), 1)
            paint.dot(x, y, 3.6, paint.accent)
        paint.line(left, low, right, low, fade(paint.ink, 0.25), 1)
        for t in (0, 10, 20, 30):
            paint.text(_("{number} s").format(number=t), at(t)[0], low + 7, 8.5, paint.dim, 400,
                       0 if t == 0 else 1 if t == 30 else 0.5)


class WidgetPicture(Canvas):
    """The top bar with the widget at its place, and the menu below."""

    __gtype_name__ = "AcfmWidgetPicture"

    def __init__(self):
        super().__init__(height=190, min_width=280)
        self.prefs, self.snapshot = {}, None

    def update(self, prefs, snapshot):
        self.prefs, self.snapshot = prefs, snapshot
        self.queue_draw()

    def draw(self, paint, width, height):
        prefs, white = self.prefs, rgba("#ffffff")
        desktop(paint, width, height)
        paint.fill(rounded(0, 0, width, 30, 14), rgba("#101012"))
        paint.fill(rounded(0, 14, width, 16, 0.1), rgba("#101012"))
        place = prefs.get("panel_position", "right")
        clock = width / 2 if place != "center" else width / 2 - 78
        paint.text("20:59", clock, 6, 9.5, white, 600, 0.5)
        paint.fill(rounded(14, 11, 20, 8, 4), white)
        for index in range(2):
            paint.dot(width - 18 - index * 14, 15, 4, fade(white, 0.8))
        if not prefs.get("panel"):
            paint.text(_("The widget is off"), width / 2, height / 2 + 4, 11, white, 600, 0.5)
            return
        now = readings(self.snapshot)
        text = "  ".join(now[name] for key, name in SHOWN if prefs.get(key) and name in now)
        room = width / 2 - 70
        size = 9.5
        measure = lambda: type(paint)(self, Gtk.Snapshot()).text(text, 0, 0, size, white, 600)[0]
        while text and size > 6.5 and measure() + 44 > room:
            size -= 0.5
        wide = (measure() if text else 0) + 44
        x = {"left": 44, "center": width / 2 - 46, "right": width - 44 - wide}.get(place)
        paint.fill(rounded(x, 4, wide, 22, 11), rgba("#48484c"))
        for index, load in enumerate((0.4, 0.9, 0.65, 0.5)):
            paint.fill(rounded(x + 10 + index * 5, 22 - 14 * load, 3.4, 14 * load, 1.2),
                       heat(0.5 + 0.4 * load))
        if text:
            paint.text(text, x + 34, 15 - size * paint.text_scale * 0.92, size, white, 600)
        menu = min(210, width - 20)
        left = max(10, min(width - menu - 10, x + wide / 2 - menu / 2))
        shape = rounded(left, 38, menu, height - 48, 14)
        paint.fill(shape, fade(rgba("#363639"), prefs.get("widget_opacity", 100) / 100))
        for index in range(4):
            load = (0.4, 0.9, 0.65, 0.5)[index]
            paint.fill(rounded(left + 14 + 28 * (index % 2), 52 + 28 * (index // 2), 25, 25, 4),
                       heat(0.25 + 0.6 * load))
            y = 56 + index * 14
            paint.fill(rounded(left + 82, y, menu - 98, 5, 2.5), fade(white, 0.2))
            paint.fill(rounded(left + 82, y, (menu - 98) * load, 5, 2.5),
                       heat(0.6) if index == 0 else rgba("#4a90ff"))
        paint.fill(rounded(left + 14, height - 44, menu - 28, 24, 12), fade(white, 0.14))
        paint.fill(rounded(left + 16, height - 42, 42, 20, 10), rgba("#3584e4"))
        for index in range(1, 4):
            paint.dot(left + 37 + index * (menu - 70) / 3.2, height - 32, 3.5, fade(white, 0.8))
