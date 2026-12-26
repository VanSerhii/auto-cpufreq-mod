"""Pictures of the program as a part of Ubuntu: power mode, low battery, updates."""
from gettext import gettext as _

from gi.repository import Gsk

from . import labels
from .art import Canvas, box, fade, mode_color, rgba, rounded

MODES = ("performance", "balanced", "power-saver")
GOOD = rgba("#33b36b")


def _link(paint, x0, y0, x1, y1, color, width):
    path = Gsk.PathBuilder.new()
    path.move_to(x0, y0)
    path.cubic_to((x0 + x1) / 2, y0, (x0 + x1) / 2, y1, x1, y1)
    paint.stroke(path.to_path(), width, color)


class LowBattery(Canvas):
    """A battery that runs down, coloured by the mode at each charge."""

    __gtype_name__ = "AcfmLowBattery"

    def __init__(self):
        super().__init__(height=112, min_width=260)
        self.limit, self.level, self.usual = 20, None, "balanced"

    def update(self, limit, level, usual):
        if (limit, level, usual) != (self.limit, self.level, self.usual):
            self.limit, self.level, self.usual = limit, level, usual
            self.describe(_("At {value} % or less: {profile}").format(
                value=limit, profile=labels.profile("power-saver")))
            self.queue_draw()

    def draw(self, paint, width, height):
        left, right, top, tall = 8, width - 18, 34, 44
        at = lambda percent: right - (right - left) * percent / 100  # Full on the left
        body = rounded(left, top, right - left, tall, 11)
        usual, saver = mode_color(paint, self.usual), mode_color(paint, "power-saver")
        paint.fill(rounded(right + 2, top + 13, 6, tall - 26, 3), fade(paint.ink, 0.3))
        paint.to.push_fill(body, Gsk.FillRule.WINDING)
        paint.to.append_color(fade(usual, 0.42), box(left, top, at(self.limit) - left, tall))
        paint.to.append_color(saver, box(at(self.limit), top, right - at(self.limit), tall))
        paint.to.pop()
        paint.stroke(body, 1.4, fade(paint.ink, 0.35))
        middle = top + tall / 2 - 9 * paint.text_scale
        paint.text(labels.profile(self.usual), left + 16, middle, 10.5, paint.ink, 600, 0,
                   max(40, at(self.limit) - left - 30))
        paint.icon("power-profile-power-saver-symbolic", (at(self.limit) + right) / 2,
                   top + tall / 2, min(20, max(9, (right - at(self.limit)) * 0.6)),
                   rgba("#ffffff"))
        for percent, align in ((100, 0.0), (0, 1.0)):
            paint.text(labels.percent(percent), at(percent), top + tall + 8, 9, paint.dim, 400,
                       align)
        edge = at(self.limit)
        paint.line(edge, top - 5, edge, top + tall + 6, paint.ink, 2)
        align = 1.0 if self.limit < 12 else 0.5
        paint.text(labels.percent(self.limit), edge, top + tall + 8, 10, paint.ink, 700, align)
        if self.level is not None:
            x = min(right - 6, max(left + 6, at(self.level)))
            paint.dot(x, top - 9, 5, paint.accent)
            paint.line(x, top - 9, x, top + tall, paint.accent, 2)
            near = 0.0 if x < width * 0.3 else 1.0 if x > width * 0.7 else 0.5
            paint.text(_("now {value} %").format(value=round(self.level)),
                       x + (10 if near == 0 else -10 if near == 1 else 0), top - 33, 9.5,
                       paint.accent, 600, near)


class DesktopLink(Canvas):
    """The power mode in the settings of Ubuntu, and the modes of this program."""

    __gtype_name__ = "AcfmDesktopLink"

    def __init__(self, chosen="balanced"):
        super().__init__(height=212, min_width=300)
        self.chosen = chosen
        self.describe(_("Ubuntu Settings: {profile}").format(profile=labels.profile(chosen)))

    def draw(self, paint, width, height):
        side = min(280, (width - 60) / 2)
        left, right = width / 2 - 30 - side, width / 2 + 30
        for x, title, icon in ((left, _("Ubuntu Settings"), "preferences-system-symbolic"),
                               (right, "auto-cpufreq mod", "acfm-processor-symbolic")):
            paint.fill(rounded(x, 0, side, height, 14), fade(paint.ink, 0.06))
            paint.icon(icon, x + 20, 21, 16, paint.dim)
            paint.text(title, x + 36, 21 - 9 * paint.text_scale, 10.5, paint.dim, 600, 0,
                       side - 44)
        for index, mode in enumerate(MODES):
            y, active = 66 + 48 * index, mode == self.chosen
            color = mode_color(paint, mode)
            name = labels.profile(mode)
            ring = rounded(left + 14, y - 8, 16, 16, 8)
            paint.stroke(ring, 1.6, paint.accent if active else fade(paint.ink, 0.35))
            if active:
                paint.dot(left + 22, y, 4.5, paint.accent)
            paint.text(name, left + 40, y - 9 * paint.text_scale, 10.5, paint.ink,
                       600 if active else 400, 0, side - 48)
            _link(paint, left + side - 2, y, right + 12, y, color if active
                  else fade(paint.ink, 0.22), 4 if active else 1.5)
            paint.fill(rounded(right + 12, y - 17, side - 24, 34, 17),
                       color if active else fade(color, 0.22))
            ink = rgba("#ffffff") if active and not (
                0.299 * color.red + 0.587 * color.green + 0.114 * color.blue > 0.62) else (
                rgba("#17181c") if active else paint.ink)
            paint.icon(f"power-profile-{mode}-symbolic", right + 32, y, 16, ink)
            paint.text(name, right + 48, y - 9 * paint.text_scale, 10.5, ink,
                       600 if active else 400, 0, side - 70)


class UpdateWay(Canvas):
    """From the page on GitHub to this computer."""

    __gtype_name__ = "AcfmUpdateWay"

    def __init__(self):
        super().__init__(height=108, min_width=300)
        self.describe(_("GitHub, signature, Software Updater"))

    def draw(self, paint, width, height):
        steps = (("acfm-link-symbolic", _("New version on GitHub"), paint.accent),
                 ("security-high-symbolic", _("Ubuntu checks the signature"), GOOD),
                 ("software-update-available-symbolic", _("Software Updater"), paint.accent))
        places = [width * (i + 0.5) / 3 for i in range(3)]
        for x0, x1 in zip(places, places[1:]):
            paint.line(x0 + 36, 42, x1 - 36, 42, fade(paint.ink, 0.28), 3, [1, 8])
        for x, (icon, text, color) in zip(places, steps):
            paint.dot(x, 42, 29, fade(color, 0.18))
            paint.icon(icon, x, 42, 26, color)
            paint.text(text, x, 82, 10 if width > 600 else 9, paint.ink, 600, 0.5,
                       width / 3 - 6)
