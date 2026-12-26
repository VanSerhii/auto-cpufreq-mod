"""Settings: topics on the left with a search, and a live picture on every page."""
from gettext import gettext as _

from gi.repository import Adw, Gio, GLib, Gtk, Pango

from . import language, profile_words
from .about import Updater
from .desktop_art import UpdateWay
from .palettes import LOWEST_OPACITY, PALETTES
from .scenes import RuleMap
from .settings_art import Knob, LookPicture, PacePicture, WidgetPicture

WIDGET = "auto-cpufreq-mod@VanSerhii"
WIDGET_DIR = f"/usr/share/gnome-shell/extensions/{WIDGET}"
# Settings of the processor stay on their pages. Here is the way: (setting, page, part of it).
WAYS = (("mode", "overview", ""), ("ac_profile", "automation", ""),
        ("battery_profile", "automation", ""), ("low_percent", "automation", ""),
        ("schedule", "automation", ""), ("app_rules", "automation", ""),
        ("turbo", "processor", ""), ("max_percent", "processor", ""),
        ("battery_percent", "processor", ""), ("method", "control", ""),
        ("guard", "automation", ""), ("platform", "power", "fan"),
        ("charge_limit", "power", "battery"))


def ask_shell(method, done):
    """done(answer) of the extension manager of GNOME, or None elsewhere."""
    def finished(bus, result):
        try:
            done(bus.call_finish(result).unpack()[0])
        except GLib.Error:
            done(None)  # Another desktop, not GNOME.
    Gio.bus_get_sync(Gio.BusType.SESSION).call(
        "org.gnome.Shell.Extensions", "/org/gnome/Shell/Extensions",
        "org.gnome.Shell.Extensions", method, GLib.Variant("(s)", (WIDGET,)), None,
        Gio.DBusCallFlags.NONE, 5000, None, finished)


def has_widget():
    return GLib.file_test(WIDGET_DIR, GLib.FileTest.IS_DIR)


def topics():
    """(id, title, icon, colour)"""
    found = [("look", _("Appearance"), "preferences-desktop-appearance-symbolic", "#9141ac"),
             ("readings", _("Readings"), "acfm-overview-symbolic", "#e66100")]
    if has_widget():
        found.append(("widget", _("Top bar widget"), "acfm-widget-symbolic", "#1c71d8"))
    return [*found,
            ("computer", _("Processor and battery"), "acfm-processor-symbolic", "#c01c28"),
            ("updates", _("Updates"), "software-update-available-symbolic", "#26a269")]


class SettingsDialog(Adw.Dialog):
    def __init__(self, window, goal="look"):
        super().__init__(title=_("Preferences"), content_width=1000, content_height=720)
        self.window, self.prefs = window, window.prefs
        self.topics = topics()
        self.rows, self.snapshot = [], window.snapshot
        self.set_size_request(320, 300)

        self.search = Gtk.SearchEntry(placeholder_text=_("Find a setting"), margin_top=6,
                                      margin_start=12, margin_end=12, margin_bottom=8)
        self.search.connect("search-changed", lambda *_a: self._fill())
        self.names = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.names.connect("row-activated", self._on_row)
        inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        inside.append(self.search)
        inside.append(Gtk.ScrolledWindow(child=self.names, vexpand=True,
                                         hscrollbar_policy=Gtk.PolicyType.NEVER))
        side = Adw.ToolbarView(content=inside)
        side.add_top_bar(Adw.HeaderBar())
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        view = Adw.ToolbarView(content=self.stack)
        view.add_top_bar(Adw.HeaderBar())
        self.page = Adw.NavigationPage(title=_("Preferences"), child=view)
        self.split = Adw.NavigationSplitView(
            sidebar=Adw.NavigationPage(title=_("Preferences"), child=side), content=self.page,
            min_sidebar_width=250, max_sidebar_width=290, sidebar_width_fraction=0.32)
        self.set_child(self.split)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 640sp"))
        narrow.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(narrow)

        for name, _title, _icon, _color in self.topics:
            page = Adw.PreferencesPage()
            groups = getattr(self, f"_{name}")()
            for group in groups:
                page.add(group)
            self.stack.add_named(page, name)
            for group in groups:
                self._collect(group, name)
        watch = window.client.connect("snapshot", self._on_snapshot)
        self.connect("closed", lambda _d: window.client.disconnect(watch))
        self._draw()
        self._fill()
        self.show_topic(goal)
        self.set_focus(self.names)

    # ---- topics and search ---------------------------------------------

    def _collect(self, widget, topic, above=()):
        child = widget.get_first_child()
        while child:
            if isinstance(child, Adw.PreferencesRow) and child.get_title():
                about = child.get_subtitle() if hasattr(child, "get_subtitle") else ""
                self.rows.append((child, topic, child.get_title(), about or "", above))
            self._collect(child, topic, (*above, child) if isinstance(child, Adw.ExpanderRow)
                          else above)
            child = child.get_next_sibling()

    def _fill(self):
        self.names.remove_all()
        words = self.search.get_text().casefold().split()
        if not words:
            for name, title, icon, color in self.topics:
                self._name(title, "", icon, color, 32, name)
            self._mark()
            return
        for widget, topic, title, about, above in self.rows:
            _name, place, icon, color = next(t for t in self.topics if t[0] == topic)
            whole = f"{title} {about} {place}".casefold()
            if widget.get_visible() and all(word in whole for word in words):
                self._name(title, place, icon, color, 24, topic, (widget, above))
        if not self.names.get_first_child():
            self.names.append(Gtk.ListBoxRow(
                selectable=False, activatable=False, child=Gtk.Label(
                    label=_("Nothing found"), css_classes=["dim-label"], margin_top=12)))

    def _name(self, title, about, icon, color, size, topic, target=None):
        line = Gtk.Box(spacing=12, margin_top=7, margin_bottom=7)
        line.append(Knob(icon, color, size))
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        words.append(Gtk.Label(label=title, xalign=0, wrap=True))
        if about:
            words.append(Gtk.Label(label=about, xalign=0, css_classes=["dim-label", "caption"]))
        line.append(words)
        row = Gtk.ListBoxRow(child=line)
        row.topic, row.target = topic, target
        self.names.append(row)

    def _on_row(self, _names, row):
        self.show_topic(row.topic, True)
        if row.target:
            widget, above = row.target
            for parent in above:
                parent.set_expanded(True)

            def lead():
                if not widget.get_mapped():
                    return False  # Closed in the meantime.
                widget.child_focus(Gtk.DirectionType.TAB_FORWARD) or widget.grab_focus()
                widget.add_css_class("acfm-found")
                GLib.timeout_add(1800, lambda: widget.remove_css_class("acfm-found") and False)
                return False

            GLib.timeout_add(300, lead)  # Not before the page is there.

    def show_topic(self, name, content=False):
        title = next(t[1] for t in self.topics if t[0] == name)
        self.stack.set_visible_child_name(name)
        self.page.set_title(title)
        self.split.set_show_content(content)
        self._mark()

    def _mark(self):
        row = self.names.get_first_child()
        while row:
            if getattr(row, "topic", "") == self.stack.get_visible_child_name() and (
                    not row.target):
                self.names.select_row(row)
            row = row.get_next_sibling()

    # ---- pictures ------------------------------------------------------

    @staticmethod
    def _board(picture, note=""):
        group = Adw.PreferencesGroup()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.append(picture)
        if note:
            box.append(Gtk.Label(label=note, wrap=True, justify=Gtk.Justification.CENTER,
                                 css_classes=["dim-label"]))
        group.add(box)
        return group

    def _on_snapshot(self, _client, snapshot):
        self.snapshot = snapshot
        self._draw()

    def _draw(self):
        self.look_picture.update(self.window.palettes.opacity, self.snapshot)
        if has_widget():
            self.widget_picture.update(dict(self.prefs.values), self.snapshot)
        settings = self.window.client.settings
        if settings and self.snapshot:
            self.rules.update(settings, self.snapshot)
            for key, (row, value) in self.ways.items():
                value.set_label(profile_words.value(key, settings[key]))
                row.set_visible(self._is_here(key))

    def _is_here(self, key):
        facts, laptop = self.window.facts, ("battery_profile", "low_percent", "battery_percent")
        return bool(facts.get("laptop") if key in laptop
                    else facts.get("has_turbo") if key in ("turbo", "method")
                    else facts.get("platform") if key == "platform"
                    else facts.get("charge") if key == "charge_limit" else True)

    # ---- pages: each returns its groups ----------------------------------

    def _look(self):
        self.look_picture = LookPicture()
        look = Adw.PreferencesGroup()
        codes = ("system", *language.NAMES)
        speech = Adw.ComboRow(
            title=_("Language"), subtitle=_("For the window, the help and the widget"),
            model=Gtk.StringList.new([_("Same as the system"), *language.NAMES.values()]))
        if self.prefs["language"] in codes:
            speech.set_selected(codes.index(self.prefs["language"]))
        # Later, because the list is still open while it reports the choice.
        speech.connect("notify::selected", lambda chosen, _p: GLib.timeout_add(
            200, self.window.change_language, codes[chosen.get_selected()]))
        look.add(speech)

        schemes = ("system", "light", "dark")
        scheme = Adw.ComboRow(title=_("Style"), subtitle=_("Light or dark window"),
                              model=Gtk.StringList.new(
                                  [_("Same as the system"), _("Light"), _("Dark")]))
        scheme.set_selected(schemes.index(self.prefs["scheme"])
                            if self.prefs["scheme"] in schemes else 0)

        def scheme_changed(row, _param):
            self.prefs["scheme"] = schemes[row.get_selected()]
            self.window.palettes.set_scheme(self.prefs["scheme"])

        scheme.connect("notify::selected", scheme_changed)
        look.add(scheme)
        look.add(self._palette_row())
        look.add(self._opacity_row(
            _("Window opacity"), _("With less than 100 % the desktop shines through"),
            "window_opacity", self.window.palettes.set_opacity))
        return self._board(self.look_picture), look

    def _palette_row(self):
        names = {"system": _("System colour"), "aurora": _("Aurora"), "ruby": _("Ruby"),
                 "emerald": _("Emerald"), "amber": _("Amber")}
        palettes = self.window.palettes
        row = Adw.ActionRow(title=_("Palette"), subtitle=names[palettes.name])
        swatches = Gtk.Box(spacing=8, margin_top=8, margin_bottom=8)
        first = None
        for name in PALETTES:
            swatch = Gtk.ToggleButton(
                group=first, tooltip_text=names[name], valign=Gtk.Align.CENTER,
                active=name == palettes.name, css_classes=["swatch", f"swatch-{name}"])
            swatch.update_property([Gtk.AccessibleProperty.LABEL], [names[name]])
            first = first or swatch

            def picked(button, chosen=name):
                if button.get_active():
                    self.prefs["palette"] = chosen
                    palettes.set_palette(chosen)
                    row.set_subtitle(names[chosen])

            swatch.connect("toggled", picked)
            swatches.append(swatch)
        row.add_suffix(swatches)
        return row

    def _opacity_row(self, title, about, key, apply=None):
        row = Adw.ActionRow(title=title, subtitle=about)
        scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, LOWEST_OPACITY, 100, 1)
        scale.set_value(self.prefs[key])
        scale.set_size_request(150, -1)
        scale.set_valign(Gtk.Align.CENTER)
        scale.update_property([Gtk.AccessibleProperty.LABEL], [title])
        text = Gtk.Label(label=f"{self.prefs[key]} %", width_chars=6, xalign=1,
                         css_classes=["numeric", "dim-label"])
        waiting = [0]

        def save():
            waiting[0] = 0
            self.prefs[key] = int(scale.get_value())
            self._draw()
            return False

        def changed(_scale):
            value = int(scale.get_value())
            text.set_label(f"{value} %")
            if apply:
                apply(value)
                self._draw()
            if not waiting[0]:  # While dragging, write a few times a second.
                waiting[0] = GLib.timeout_add(150, save)

        scale.connect("value-changed", changed)
        row.add_suffix(scale)
        row.add_suffix(text)
        return row

    def _readings(self):
        pace = PacePicture()
        pace.update(self.prefs["interval"])
        group = Adw.PreferencesGroup()
        interval = Adw.SpinRow.new_with_range(1, 10, 1)
        interval.set_title(_("Refresh every, seconds"))
        interval.set_subtitle(_("More often shows short peaks, less often uses less energy"))
        interval.set_value(self.prefs["interval"])

        def interval_changed(row, _param):
            self.prefs["interval"] = int(row.get_value())
            pace.update(self.prefs["interval"])
            self.window.restart_timer()

        interval.connect("notify::value", interval_changed)
        group.add(interval)
        return self._board(pace, _(
            "Only for this window. The service watches the temperature every two seconds, also "
            "when the window is closed.")), group

    def _widget(self):
        """What the GNOME widget shows. It reads these values from ui.json."""
        self.widget_picture = WidgetPicture()
        group = Adw.PreferencesGroup()

        def keep(key, value):
            self.prefs[key] = value
            self._draw()

        main = Adw.SwitchRow(title=_("Show in the top bar"), subtitle=_(
            "Without it the tile in the quick settings stays"), active=self.prefs["panel"])
        group.add(main)
        places = ("left", "center", "right")
        place = Adw.ComboRow(title=_("Position"), subtitle=_("Where in the top bar"),
                             model=Gtk.StringList.new([_("Left"), _("Center"), _("Right")]))
        if self.prefs["panel_position"] in places:
            place.set_selected(places.index(self.prefs["panel_position"]))
        place.connect("notify::selected", lambda row, _p: keep(
            "panel_position", places[row.get_selected()]))
        group.add(place)
        group.add(self._opacity_row(
            _("Menu opacity"), _("The menu that opens with a click"), "widget_opacity"))
        shown = Adw.PreferencesGroup(title=_("Readings in the top bar"), description=_(
            "All of them are in the menu. Choose here what is always in sight."))
        for key, title in (("panel_freq", _("Frequency")), ("panel_temp", _("Temperature")),
                           ("panel_power", _("CPU power")), ("panel_load", _("CPU load")),
                           ("panel_battery", _("Battery"))):
            row = Adw.SwitchRow(title=title, active=self.prefs[key])
            row.connect("notify::active", lambda r, _p, k=key: keep(k, r.get_active()))
            shown.add(row)

        def enabled(ok):
            if not ok:
                self.window.toasts.add_toast(Adw.Toast(
                    title=_("Log out and in again to see the widget")))

        def changed(row, _param):
            keep("panel", row.get_active())
            for part in (place, shown):
                part.set_sensitive(row.get_active())
            if row.get_active():
                ask_shell("EnableExtension", enabled)

        def known(info):
            if info is not None and not info.get("enabled", False):
                main.set_active(False)  # Installed, but not switched on yet.
            for part in (place, shown):
                part.set_sensitive(main.get_active())
            main.connect("notify::active", changed)

        ask_shell("GetExtensionInfo", known)
        return self._board(self.widget_picture), group, shown

    def _computer(self):
        self.rules, self.ways = RuleMap(), {}
        group = Adw.PreferencesGroup(title=_("What is set now"), description=_(
            "Click a line to open the page on which it is changed."))
        for key, page, part in WAYS:
            row = Adw.ActionRow(title=GLib.markup_escape_text(profile_words.title(key)),
                                subtitle=GLib.markup_escape_text(profile_words.explain(key)),
                                activatable=True)
            row.set_subtitle_lines(0)
            value = Gtk.Label(css_classes=["heading"])
            if key == "schedule":  # It may hold twelve times.
                value.set_ellipsize(Pango.EllipsizeMode.END)
                value.set_width_chars(16)
                value.set_xalign(1)
            row.add_suffix(value)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", self._go, page, part)
            group.add(row)
            self.ways[key] = row, value
        return self._board(self.rules), group

    def _go(self, _row, page, part):
        self.window.stack.set_visible_child_name(page)
        if part:
            self.window.pages[page].choose(part)
        self.close()

    def _updates(self):
        return self._board(UpdateWay()), Updater(self.window)
