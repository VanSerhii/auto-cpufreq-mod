"""Mode switch: four choices and a marker that slides to the chosen one."""
from gi.repository import Gtk, Pango

from . import labels
from .art import Canvas, box, fade, mix, rgba, rounded

MODES = (
    ("auto", "acfm-auto-symbolic"),
    ("power-saver", "power-profile-power-saver-symbolic"),
    ("balanced", "power-profile-balanced-symbolic"),
    ("performance", "power-profile-performance-symbolic"),
)


class _Track(Canvas):
    __gtype_name__ = "AcfmModeTrack"

    def __init__(self):
        super().__init__(height=52, min_width=200)
        self.set_accessible_role(Gtk.AccessibleRole.PRESENTATION)

    def draw(self, paint, width, height):
        paint.fill(rounded(0, 0, width, height, height / 2), fade(paint.ink, 0.08))
        cell = (width - 8) / len(MODES)
        x = 4 + cell * self.values.get("place", 0)
        found, accent = self.get_style_context().lookup_color("accent_bg_color")
        accent = accent if found else rgba("#3584e4")
        marker = rounded(x, 4, cell, height - 8, height / 2)
        paint.fill_gradient(marker, box(x, 4, cell, height - 8), (x, 4), (x, height - 4),
                            [(0, mix(accent, rgba("#ffffff"), 0.16)), (1, accent)])


class ModeBar(Gtk.Overlay):
    def __init__(self, chosen):
        super().__init__()
        self.track = _Track()
        self.set_child(self.track)
        row = Gtk.Box(homogeneous=True, margin_start=4, margin_end=4,
                      css_classes=["mode-bar"])
        self.buttons, self.labels, first = {}, [], None
        for index, (mode, icon) in enumerate(MODES):
            content = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
            content.append(Gtk.Image(icon_name=icon, pixel_size=18))
            text = Gtk.Label(label=labels.profile(mode), ellipsize=Pango.EllipsizeMode.END)
            content.append(text)
            self.labels.append(text)
            button = Gtk.ToggleButton(child=content, group=first, css_classes=["flat"],
                                      tooltip_text=labels.profile(mode))
            button.update_property([Gtk.AccessibleProperty.LABEL], [labels.profile(mode)])
            first = first or button

            def toggled(source, name=mode, place=index):
                if source.get_active():
                    self.track.show(place=float(place))
                    chosen(name)

            button.connect("toggled", toggled)
            row.append(button)
            self.buttons[mode] = button
        self.add_overlay(row)
        self.set_measure_overlay(row, True)  # Wide fonts must widen the track too.
