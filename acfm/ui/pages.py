"""Pages of the main window: an infographic on top, then the settings."""
from gettext import gettext as _

from gi.repository import Adw, GLib, Gtk, Pango

from ..core.engine import charge_level
from ..core.history import flatten
from ..core.settings import DEFAULTS
from . import labels
from .desktop_art import LowBattery
from .modebar import ModeBar
from .profiles import ProfilesSection
from .schedule import ScheduleGroup
from .scenes import CoreStrips, LimitStrips, Portrait, RuleMap, SpeedRuler, Timeline

SAVE_DELAY = 700  # ms, so that holding a +/- button saves once.


def fact_row(title):
    """A row with a value that can be selected and copied."""
    row = Adw.ActionRow(title=title)
    value = Gtk.Label(
        label=labels.NO_DATA, selectable=True, wrap=True, xalign=1,
        wrap_mode=Pango.WrapMode.WORD, natural_wrap_mode=Gtk.NaturalWrapMode.NONE,
        css_classes=["dim-label", "numeric"])
    row.add_suffix(value)
    row.value = value
    return row


class Page(Gtk.ScrolledWindow):
    def __init__(self, client):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.client = client
        self.loading = False
        self._timers = {}
        self.content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=26, margin_top=8,
            margin_bottom=32, margin_start=16, margin_end=16)
        self.set_child(Adw.Clamp(
            maximum_size=1120, tightening_threshold=900, child=self.content))
        self.columns = []  # Side by side in a wide window; the window stacks them.

    def add(self, widget):
        self.content.append(widget)
        return widget

    def heading(self, title, note=""):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_start=14,
                      margin_top=6)
        box.append(Gtk.Label(label=title, xalign=0, css_classes=["title-3"]))
        if note:
            box.append(Gtk.Label(label=note, xalign=0, wrap=True, css_classes=["dim-label"]))
        return self.add(box)

    def split(self, *widgets):
        row = Gtk.Box(spacing=26, homogeneous=True)
        for widget in widgets:
            widget.set_valign(Gtk.Align.START)
            row.append(widget)
        self.columns.append(row)
        return self.add(row)

    @staticmethod
    def group(title="", description=""):
        return Adw.PreferencesGroup(
            title=GLib.markup_escape_text(title),
            description=GLib.markup_escape_text(description))

    def on_capabilities(self, facts):
        pass

    def on_history(self, rows):
        pass

    def on_snapshot(self, snapshot):
        pass

    def show_settings(self, settings):
        self.loading = True  # Showing a value must not save it again.
        try:
            self.on_settings(settings)
        finally:
            self.loading = False

    def on_settings(self, settings):
        pass

    def save(self, **changes):
        if not self.loading:
            self.client.update(**changes)

    def save_later(self, key, value):
        if self.loading:
            return
        if key in self._timers:
            GLib.source_remove(self._timers[key])

        def send():
            del self._timers[key]
            self.client.update(**{key: value()})
            return False

        self._timers[key] = GLib.timeout_add(SAVE_DELAY, send)

    def choice_row(self, title, key, options, subtitle=""):
        """A drop-down for a setting; options are (value, label) pairs."""
        values = [value for value, _label in options]
        row = Adw.ComboRow(title=title, subtitle=subtitle, model=Gtk.StringList.new(
            [label for _value, label in options]))
        row.connect("notify::selected",
                    lambda r, _p: self.save(**{key: values[r.get_selected()]}))
        row.show_value = lambda value: row.set_selected(values.index(value))
        return row


class OverviewPage(Page):
    def __init__(self, client):
        super().__init__(client)
        self.has_turbo = False
        self.portrait = self.add(Portrait())
        control = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.mode_bar = ModeBar(self._on_mode)
        self.modes = self.mode_bar.buttons
        control.append(self.mode_bar)
        self.reason = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER,
                                css_classes=["dim-label"])
        control.append(self.reason)
        self.control = control
        self.add(Adw.Clamp(
            maximum_size=880, tightening_threshold=860, child=control))
        self.timeline = self.add(Timeline())

    def _on_mode(self, mode):
        if not self.loading:
            self.client.set_mode(mode)

    def on_history(self, rows):
        self.timeline.merge(rows)

    def on_settings(self, settings):
        self.modes[settings["mode"]].set_active(True)

    def on_capabilities(self, facts):
        self.portrait.set_facts(facts)
        self.timeline.facts = facts
        self.has_turbo = facts["has_turbo"]
        self.control.set_sensitive(facts["control"] != "none")

    def on_snapshot(self, snapshot):
        self.portrait.update(snapshot)
        guard = snapshot["guard"]
        self.timeline.guard = guard["limit"] if guard["enabled"] else None
        self.timeline.add({"time": snapshot["sample"]["time"], **flatten(snapshot)})
        text = labels.reason(snapshot)
        if snapshot["guard"]["active"]:
            text = _("Limiting to {value} of top speed").format(
                value=labels.percent(snapshot["guard"]["max_percent"]))
        elif self.has_turbo:
            # So that one line tells both: the mode, and who is in charge of turbo.
            text += ". " + (
                _("Turbo: the program decides") if snapshot["watcher"]
                else _("Turbo: the processor decides") if snapshot["cpu"]["turbo"]
                else _("Turbo is off"))
        self.reason.set_label(text)


class ProcessorPage(Page):
    def __init__(self, client):
        super().__init__(client)
        self.heading(_("Core speed"), _("Each dot is a core. It moves along the scale "
                                        "as the core speeds up."))
        self.ruler = self.add(SpeedRuler())

        self.limits = self.group(
            _("Limits"), _("They apply in every mode. The thermal guard can go lower."))
        self.turbo = self.choice_row(_("Turbo boost"), "turbo", (
            ("auto", _("By mode")), ("on", _("Always on")), ("off", _("Always off"))))
        self.limits.add(self.turbo)
        self.maximum = Adw.SpinRow.new_with_range(20, 100, 5)
        self.maximum.set_title(_("Highest frequency"))
        self.maximum.set_subtitle(_("Percent of what the processor can do"))
        self.maximum.connect("notify::value", lambda *_a: self.save_later(
            "max_percent", lambda: int(self.maximum.get_value())))
        self.limits.add(self.maximum)
        self.on_battery = Adw.ExpanderRow(
            title=_("Own limit on battery"), show_enable_switch=True, visible=False,
            subtitle=_("Otherwise the same as above"))
        self.on_battery.connect("notify::enable-expansion", self._on_battery_changed)
        self.battery_maximum = Adw.SpinRow.new_with_range(20, 100, 5)
        self.battery_maximum.set_title(_("Highest frequency on battery"))
        self.battery_maximum.set_subtitle(_("Percent of what the processor can do"))
        self.battery_maximum.connect("notify::value", self._on_battery_changed)
        self.on_battery.add_row(self.battery_maximum)
        self.limits.add(self.on_battery)
        self.quick = Adw.SwitchRow(title=_("Quick reaction"), subtitle=_(
            "Speeds up at once after waiting for a disk or the network. Only on mains "
            "power."))
        self.quick.connect("notify::active", lambda row, _p: self.save(
            quick=row.get_active()))
        self.limits.add(self.quick)

        facts = self.group(_("Details"))
        self.rows = {
            "model": fact_row(_("Model")),
            "count": fact_row(_("Cores and threads")),
            "driver": fact_row(_("Kernel driver")),
            "governor": fact_row(_("Governor")),
            "epp": fact_row(_("Energy preference")),
            "turbo": fact_row(_("Turbo boost")),
            "critical": fact_row(_("Critical temperature")),
        }
        for row in self.rows.values():
            facts.add(row)

        self.heading(_("What holds the processor back"), _(
            "Why it does not run at its top speed under load. The strips show when, "
            "the percent how much of the busy time."))
        self.held = self.add(LimitStrips())

        self.heading(_("Load by core"), _("The last minutes, from cold to hot."))
        self.strips = self.add(CoreStrips())
        self.split(self.limits, facts)

    def _on_battery_changed(self, *_args):
        self.save_later("battery_percent", lambda: int(self.battery_maximum.get_value())
                        if self.on_battery.get_enable_expansion() else 0)

    def on_capabilities(self, facts):
        self.ruler.facts = facts
        self.on_battery.set_visible(facts["laptop"])
        self.strips.kinds = facts["kinds"]
        self.held.set_names(facts["reasons"])
        self.ruler.set_visible(facts["control"] != "none")
        self.limits.set_sensitive(facts["control"] != "none")
        self.turbo.set_visible(facts["has_turbo"])
        self.quick.set_visible(facts["has_quick"])
        self.rows["model"].value.set_label(facts["model"] or labels.NO_DATA)
        self.rows["count"].value.set_label(f"{facts['cores']} / {facts['threads']}")
        self.rows["driver"].value.set_label(facts["driver"] or _("None"))
        self.rows["epp"].set_visible(facts["has_epp"])
        self.rows["critical"].set_visible(facts["temp_critical"] is not None)
        self.rows["critical"].value.set_label(labels.degrees(facts["temp_critical"]))

    def on_history(self, rows):
        self.strips.replace(rows)
        self.held.replace(rows)

    def on_settings(self, settings):
        self.turbo.show_value(settings["turbo"])
        self.quick.set_active(settings["quick"])
        self.maximum.set_value(settings["max_percent"])
        if "battery_percent" in self._timers:
            return  # A newer choice of the user is on its way.
        self.on_battery.set_enable_expansion(settings["battery_percent"] != 0)
        self.battery_maximum.set_value(settings["battery_percent"] or settings["max_percent"])

    def on_snapshot(self, snapshot):
        state = snapshot["cpu"]
        self.ruler.update(snapshot)
        self.strips.add(snapshot["sample"])
        self.held.add(snapshot["sample"])
        self.rows["governor"].value.set_label(state["governor"] or labels.NO_DATA)
        self.rows["epp"].value.set_label(state["epp"] or labels.NO_DATA)
        self.rows["turbo"].value.set_label(labels.on_off(state["turbo"]))


class AutomationPage(Page):
    def __init__(self, client):
        super().__init__(client)
        self.heading(_("What decides the mode"),
                     _("The bright line is in force now. The higher a reason stands, the more it counts."))
        # Without this, a mode chosen by hand looks as if the rules were broken.
        self.waiting = Adw.ActionRow(
            title=_("These rules are waiting"),
            subtitle=_("You chose a mode yourself, so it stays the same on mains and on "
                       "battery."))
        button = Gtk.Button(label=_("Switch to Automatic"), valign=Gtk.Align.CENTER,
                            css_classes=["suggested-action"])
        button.connect("clicked", lambda _b: client.set_mode("auto"))
        self.waiting.add_suffix(button)
        waiting = Adw.PreferencesGroup(visible=False)
        waiting.add(self.waiting)
        self.waiting_group = self.add(waiting)
        self.map = self.add(RuleMap())
        self.heading(_("Profiles"), _(
            "All these settings in one file: for another computer, for later, or for others. "
            "You always see what would change before a profile is used."))
        self.profiles = self.add(ProfilesSection(client))
        profiles = [(p, labels.profile(p))
                    for p in ("power-saver", "balanced", "performance")]
        source = self.group(
            _("Automatic mode"), _("Used when the mode is set to Automatic."))
        self.ac = self.choice_row(_("On mains power"), "ac_profile", profiles)
        self.battery = self.choice_row(_("On battery"), "battery_profile", profiles)
        source.add(self.ac)
        source.add(self.battery)
        self.low = Adw.ExpanderRow(
            title=_("Power Saver at a low battery"), show_enable_switch=True, visible=False,
            subtitle=_("In every mode. A mode that you choose after that stays."))
        self.low.set_subtitle_lines(0)
        self.low.connect("notify::enable-expansion", self._on_low_changed)
        self.low_level = Adw.SpinRow.new_with_range(5, 50, 1)
        self.low_level.set_title(_("At this charge or less, %"))
        self.low_level.connect("notify::value", self._on_low_changed)
        self.low.add_row(self.low_level)
        self.low_picture = LowBattery()
        for side in ("top", "bottom", "start", "end"):
            getattr(self.low_picture, f"set_margin_{side}")(14)
        self.low.add_row(Gtk.ListBoxRow(child=self.low_picture, activatable=False,
                                        focusable=False))
        source.add(self.low)

        guard = self.group(
            _("Thermal guard"),
            _("Lowers the frequency step by step while the processor stays too hot. "
              "Works even when this window is closed."))
        self.guard = Adw.SwitchRow(title=_("Protect from overheating"))
        self.guard.connect("notify::active", lambda row, _p: self.save(
            guard=row.get_active()))
        guard.add(self.guard)
        self.custom = Adw.ExpanderRow(
            title=_("Own temperature limit"), show_enable_switch=True)
        self.custom.connect("notify::enable-expansion", self._on_limit_changed)
        self.limit = Adw.SpinRow.new_with_range(60, 105, 1)
        self.limit.set_title(_("Limit, °C"))
        self.limit.connect("notify::value", self._on_limit_changed)
        self.custom.add_row(self.limit)
        guard.add(self.custom)

        apps = self.group(
            _("Programs"),
            _("Automatic mode switches to Performance while one of them is running."))
        self.rules = Adw.SwitchRow(title=_("Watch for programs"))
        self.rules.connect("notify::active", lambda row, _p: self.save(
            app_rules=row.get_active()))
        apps.add(self.rules)
        self.new_app = Adw.EntryRow(title=_("Add a process name"), show_apply_button=True)
        self.new_app.connect("apply", self._on_add)
        apps.add(self.new_app)
        self.apps_group = apps
        self.schedule = ScheduleGroup(self.save)

        warn = self.group(_("Warnings"), _(
            "As a notification of the desktop, also when this window is closed."))
        self.alerts = {}
        for name, title, note in (
                ("hot", _("Too hot"), _("Just below the critical temperature")),
                ("fan", _("Fan has stopped"), _("Although the processor is warm")),
                ("drain", _("Battery drains fast"),
                 _("Much more than usual on this computer, for five minutes"))):
            row = Adw.SwitchRow(title=title, subtitle=note)
            row.connect("notify::active", lambda _r, _p: self.save(alerts={
                n: r.get_active() for n, r in self.alerts.items()}))
            self.alerts[name] = row
            warn.add(row)
        left, right = (Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=26)
                       for _side in range(2))
        for group in (source, guard, warn):
            left.append(group)
        for group in (self.schedule, apps):
            right.append(group)
        self.split(left, right)
        self.battery_mode = "balanced"
        self.app_rows = []
        self.apps = []

    def _on_limit_changed(self, *_args):
        self.save_later("guard_limit", lambda: int(self.limit.get_value())
                        if self.custom.get_enable_expansion() else 0)

    def _on_low_changed(self, *_args):
        self.save_later("low_percent", lambda: int(self.low_level.get_value())
                        if self.low.get_enable_expansion() else 0)

    def _on_add(self, row):
        name = row.get_text().strip()
        row.set_text("")
        if name and name not in self.apps:
            self.save(apps=[*self.apps, name])

    def on_capabilities(self, facts):
        self.profiles.update(facts=facts)

    def on_settings(self, settings):
        self.map.update(settings=settings)
        self.profiles.update(settings=settings)
        self.ac.show_value(settings["ac_profile"])
        self.battery.show_value(settings["battery_profile"])
        self.battery_mode = settings["battery_profile"] if settings["mode"] == "auto" else (
            settings["mode"])
        self.guard.set_active(settings["guard"])
        self.custom.set_sensitive(settings["guard"])
        self.custom.set_enable_expansion(settings["guard_limit"] != 0)
        if settings["guard_limit"]:
            self.limit.set_value(settings["guard_limit"])
        if "low_percent" not in self._timers:
            self.low.set_enable_expansion(settings["low_percent"] != 0)
            self.low_level.set_value(settings["low_percent"] or DEFAULTS["low_percent"])
        self.rules.set_active(settings["app_rules"])
        self.schedule.show_schedule(settings["schedule"])
        for name, row in self.alerts.items():
            row.set_active(settings["alerts"][name])
        if settings["apps"] != self.apps or not self.app_rows:
            self._show_apps(settings["apps"])

    def on_snapshot(self, snapshot):
        self.map.update(snapshot=snapshot)
        self.profiles.update(snapshot=snapshot)
        batteries = snapshot["sample"]["batteries"]
        self.low.set_visible(bool(batteries))
        self.low_picture.update(int(self.low_level.get_value()), charge_level(batteries),
                                self.battery_mode)
        self.waiting_group.set_visible(snapshot["reason"] == "manual")
        self.alerts["fan"].set_visible(snapshot["sample"]["fan"] is not None)
        self.alerts["drain"].set_visible(bool(snapshot["sample"]["batteries"]))
        limit = snapshot["guard"]["limit"]
        self.guard.set_subtitle(_("Starts at {value}").format(value=labels.degrees(limit)))
        if not self.custom.get_enable_expansion():
            self.loading = True
            self.limit.set_value(limit)
            self.loading = False

    def _show_apps(self, apps):
        for row in self.app_rows:
            self.apps_group.remove(row)
        self.apps, self.app_rows = list(apps), []
        for name in apps:
            row = Adw.ActionRow(title=GLib.markup_escape_text(name))
            button = Gtk.Button(
                icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                tooltip_text=_("Remove {name}").format(name=name), css_classes=["flat"])
            button.connect("clicked", lambda _b, n=name: self.save(
                apps=[a for a in self.apps if a != n]))
            row.add_suffix(button)
            self.apps_group.add(row)
            self.app_rows.append(row)
