"""Which programs use the electricity: a stream that splits, and a list."""
import time
from gettext import gettext as _

from gi.repository import Adw, Gio, GLib, Graphene, Gsk, Gtk

from . import labels
from .art import WHITE_TEXT, Canvas, box, fade, heat, mix, rounded
from .pages import Page

ASK_SECONDS = 5
SHOWN = 5  # Programs with a branch of their own in the picture.


def describe(item, cache={}):
    """(name, icon) of a program. Found once, because it means reading files."""
    key = item["name"], item["kind"]
    if key not in cache:
        cache[key] = _find(*key)
    return cache[key]


def _find(name, kind):
    if kind == "kernel":
        return "Linux", Gio.ThemedIcon.new("computer-symbolic")
    known = {
        "org.gnome.Shell": (_("Desktop"), "user-desktop-symbolic"),
        "session": (_("Desktop"), "user-desktop-symbolic"),
        "terminal": (_("Terminal"), "utilities-terminal-symbolic"),
        "auto-cpufreq-mod": (_("Service of this program"), "acfm-processor-symbolic"),
    }.get(name)
    if known:
        return known[0], Gio.ThemedIcon.new(known[1])
    if kind == "user":
        for entry in (name, name.split("_")[0]):
            try:
                app = Gio.DesktopAppInfo.new(f"{entry}.desktop")
            except TypeError:
                continue
            if app:
                return app.get_display_name(), app.get_icon() or _plain(kind)
    parts = [p for p in name.split(".") if p not in ("org", "com", "io", "desktop", "app")]
    return parts[-1] if parts and "." in name else name, _plain(kind)


def _plain(kind):
    return Gio.ThemedIcon.new("application-x-executable-symbolic" if kind == "user"
                              else "emblem-system-symbolic")


def symbolic(icon):
    return isinstance(icon, Gio.ThemedIcon) and icon.get_names()[0].endswith("-symbolic")


def branches(usage):
    """[(key, name, icon, watts, part of the heat scale)], the largest first."""
    found = [i for i in usage["programs"] if (i["watts"] or 0) >= 0.05]
    found.sort(key=lambda i: i["watts"], reverse=True)
    result = [(f"{i['kind']}/{i['name']}", *describe(i), i["watts"], "program")
              for i in found[:SHOWN]]
    more = sum(i["watts"] for i in found[SHOWN:])
    if more >= 0.05:
        result.append(("more", _("Other programs"),
                       Gio.ThemedIcon.new("view-more-horizontal-symbolic"), more, "program"))
    if usage["rest"]:
        result.append(("rest", _("Processor at rest"),
                       Gio.ThemedIcon.new("acfm-processor-symbolic"), usage["rest"], "rest"))
    if usage["draw"] and usage["package"] and usage["draw"] > usage["package"] + 0.2:
        result.append(("around", _("Screen, disk, radio and the rest"),
                       Gio.ThemedIcon.new("video-display-symbolic"),
                       usage["draw"] - usage["package"], "around"))
    return result


class Streams(Canvas):
    """The electricity splits on its way: the wider the branch, the more watts."""

    __gtype_name__ = "AcfmStreams"

    def __init__(self):
        super().__init__(height=430, min_width=300)
        self.ways, self.on_ac = [], True

    def update(self, usage):
        self.ways, self.on_ac = branches(usage), usage["on_ac"]
        self.show(watts={way[0]: way[3] for way in self.ways})
        self.describe(", ".join(f"{name}: {labels.watts(watts)}"
                                for _k, name, _i, watts, _c in self.ways))

    def draw(self, paint, width, height):
        if not self.ways:
            paint.text(_("Measuring, this takes a few seconds…"), width / 2, height / 2 - 10,
                       12, paint.dim, 400, 0.5)
            return
        watts = [max(0.0, self.values["watts"].get(way[0], 0)) for way in self.ways]
        total = max(0.1, sum(watts))
        narrow = width < 560
        x0, x1 = 84 if not narrow else 46, width - (330 if not narrow else 178)
        radius = 60 if not narrow else 32
        trunk = 1.9 * radius
        cells = [max(48.0, trunk * value / total + 14) for value in watts]
        begin, top = (height - sum(cells)) / 2, (height - trunk) / 2
        colors = {"program": None, "rest": mix(paint.accent, paint.ink, 0.35),
                  "around": fade(paint.ink, 0.45)}
        number, programs = 0, sum(way[4] == "program" for way in self.ways)
        for (_key, name, icon, _w, kind), value, cell in zip(self.ways, watts, cells):
            tall = trunk * value / total
            color = colors[kind]
            if color is None:
                color = heat(0.80 - 0.42 * number / max(1, programs - 1))
                number += 1
            middle, wide = begin + cell / 2, max(1.5, tall)
            begin += cell
            path = Gsk.PathBuilder.new()
            half = (x0 + x1) / 2
            path.move_to(x0, top)
            path.cubic_to(half, top, half, middle - wide / 2, x1, middle - wide / 2)
            path.line_to(x1, middle + wide / 2)
            path.cubic_to(half, middle + wide / 2, half, top + tall, x0, top + tall)
            path.close()
            paint.fill_gradient(path.to_path(), box(x0, 0, x1 - x0, height), (x0, 0), (x1, 0),
                                [(0, fade(color, 0.45)), (1, fade(color, 0.95))])
            top += tall
            self._icon(paint, icon, x1 + 26, middle, 26, color)
            space = width - x1 - 62
            paint.text(name, x1 + 48, middle - 18 * paint.text_scale, 10.5, paint.ink, 500,
                       width=space)
            paint.text(labels.watts(value), x1 + 48, middle, 10.5, paint.dim, 400,
                       width=space)
        middle = height / 2
        center = x0
        paint.glow(center, middle, radius * 1.9, radius * 1.9, fade(paint.accent, 0.30))
        paint.dot(center, middle, radius, paint.accent)
        ink = WHITE_TEXT
        paint.icon("acfm-plug-symbolic" if self.on_ac else "battery-good-symbolic",
                   center, middle - radius * 0.32, radius * 0.56, ink)
        paint.text(labels.watts(total), center, middle + radius * 0.10,
                   15 if not narrow else 10, ink, 700, 0.5)

    def _icon(self, paint, icon, x, y, size, color):
        if symbolic(icon):
            paint.dot(x, y, size * 0.6, fade(color, 0.22))
            paint.icon(icon.get_names()[0], x, y, size * 0.62, paint.ink)
            return
        theme = Gtk.IconTheme.get_for_display(self.get_display())
        picture = theme.lookup_by_gicon(icon, size, self.get_scale_factor(),
                                        Gtk.TextDirection.NONE, 0)
        paint.to.save()
        paint.to.translate(Graphene.Point().init(x - size / 2, y - size / 2))
        picture.snapshot(paint.to, size, size)
        paint.to.restore()


class ShareBar(Canvas):
    """A thin bar in a row of the list."""

    __gtype_name__ = "AcfmShareBar"

    def __init__(self):
        super().__init__(height=12, min_width=90)
        self.set_hexpand(False)
        self.set_valign(Gtk.Align.CENTER)

    def do_measure(self, orientation, _for_size):
        return (120, 120, -1, -1) if orientation == Gtk.Orientation.HORIZONTAL else (
            12, 12, -1, -1)

    def draw(self, paint, width, height):
        part = max(0, min(1, self.values.get("part", 0)))
        paint.fill(rounded(0, 3, width, 6, 3), paint.faint)
        if part > 0.005:
            paint.fill(rounded(0, 3, max(6, width * part), 6, 3),
                       heat(0.35 + 0.45 * part))


class ProgramsPage(Page):
    def __init__(self, client):
        super().__init__(client)
        self.asked, self.rows, self.narrow = 0.0, [], False
        self.heading(_("What uses the electricity"), _(
            "The watts of the processor are measured and shared out by the work of each "
            "program. This is an estimate."))
        self.streams = self.add(Streams())
        self.list = self.add(self.group())
        self.empty = Adw.ActionRow(title=_("Measuring, this takes a few seconds…"))
        self.list.add(self.empty)
        self.connect("map", lambda _w: self.ask(True))

    def set_narrow(self, narrow):
        self.narrow = narrow
        for row in self.rows:
            row.bar.set_visible(not narrow)

    def ask(self, now=False):
        if self.get_mapped() and (now or time.monotonic() - self.asked >= ASK_SECONDS):
            self.asked = time.monotonic()
            self.client.load_programs(self.on_programs)

    def on_snapshot(self, _snapshot):
        self.ask()

    def on_programs(self, usage):
        self.streams.update(usage)
        self.list.set_title(GLib.markup_escape_text(
            _("Since the start or the last change to mains") if usage["on_ac"]
            else _("Since you unplugged the computer")))
        whole = sum(i["wh"] for i in usage["programs"])
        self.list.set_description(GLib.markup_escape_text(", ".join(filter(None, (
            labels.duration(usage["seconds"]) if usage["seconds"] else "",
            _("{value} for programs").format(value=labels.little_energy(whole)) if whole else "")))))
        found = [i for i in usage["programs"] if i["busy"] >= 0.5]
        self.empty.set_visible(not found)
        while len(self.rows) < len(found):
            row = Adw.ActionRow()
            row.icon = Gtk.Image(pixel_size=28)
            row.add_prefix(row.icon)
            row.bar, row.value = ShareBar(), Gtk.Label(
                css_classes=["numeric"], width_chars=9, xalign=1)
            row.bar.set_visible(not self.narrow)
            row.add_suffix(row.bar)
            row.add_suffix(row.value)
            self.list.add(row)
            self.rows.append(row)
        busiest = max((i["busy"] for i in found), default=1)
        for index, row in enumerate(self.rows):
            row.set_visible(index < len(found))
            if index >= len(found):
                continue
            item = found[index]
            name, icon = describe(item)
            row.set_title(GLib.markup_escape_text(name))
            row.icon.set_from_gicon(icon)
            row.icon.set_pixel_size(20 if symbolic(icon) else 28)
            row.set_subtitle(GLib.markup_escape_text(", ".join(filter(None, (
                _("now {value}").format(value=labels.watts(item["watts"]))
                if item["watts"] is not None else
                _("now {value}").format(value=labels.percent(item["percent"])),
                _("processor time {time}").format(time=labels.work_time(item["busy"])))))))
            row.bar.show(part=item["busy"] / busiest)
            row.value.set_label(labels.little_energy(item["wh"]) if whole else "")
