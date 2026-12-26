"""Main window: pages behind a switcher, and messages above them."""
from gettext import gettext as _

from gi.repository import Adw, Gio, GLib, Gtk

from . import labels
from .about import AboutDialog, check_daily
from .control import ControlPage
from .expert import ExpertPage
from .help import HelpDialog
from .pages import AutomationPage, OverviewPage, ProcessorPage
from .power import PowerPage
from .report import ReportDialog
from .settings import SettingsDialog, ask_shell
from .tools import ToolsPage
from .usage import describe

UNIT = "auto-cpufreq-mod.service"


class Window(Adw.ApplicationWindow):
    def __init__(self, app, client, prefs, palettes):
        super().__init__(application=app, title="auto-cpufreq mod",
                         default_width=1080, default_height=860,
                         width_request=360, height_request=360)
        self.add_css_class("acfm-main")
        self.client, self.prefs, self.palettes = client, prefs, palettes
        self._timer = None
        self.snapshot, self.facts = None, {}
        self.release = None  # A newer version, once one was found.

        self.pages = {}
        self.stack = Adw.ViewStack(vexpand=True)
        for name, title, icon, kind in (
            ("overview", _("Overview"), "acfm-overview-symbolic", OverviewPage),
            ("processor", _("Processor"), "acfm-processor-symbolic", ProcessorPage),
            ("power", _("Power"), "acfm-plug-symbolic", PowerPage),
            ("automation", _("Automation"), "acfm-automation-symbolic", AutomationPage),
            ("control", _("Control"), "acfm-control-symbolic", ControlPage),
            ("tools", _("Tools"), "acfm-tools-symbolic", ToolsPage),
            ("expert", _("Expert"), "acfm-expert-symbolic", ExpertPage),
        ):
            self.pages[name] = kind(client, prefs) if name == "power" else kind(client)
            self.stack.add_titled_with_icon(self.pages[name], name, title, icon)

        menu = Gio.Menu()
        menu.append(_("Preferences"), "win.preferences")
        menu.append(_("Help"), "win.help")
        menu.append(_("Report a problem"), "win.report")
        menu.append(_("About auto-cpufreq mod"), "win.about")

        self.conflict = Adw.Banner(button_label=_("Details"))
        self.conflict.connect("button-clicked", self._show_conflicts)
        self.problem = Adw.Banner(button_label=_("Details"))
        self.problem.connect("button-clicked", self._show_problems)
        self.toasts = Adw.ToastOverlay(child=self.stack)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.update = Adw.Banner(button_label=_("Details"))
        self.update.connect("button-clicked", self._show_about)
        for child in (self.update, self.conflict, self.problem, self.toasts):
            body.append(child)

        self.missing = Adw.StatusPage(
            icon_name="acfm-processor-symbolic", title=_("The service is not running"),
            description=_("It controls the processor and has to run in the background."))
        start = Gtk.Button(label=_("Start the Service"), halign=Gtk.Align.CENTER,
                           css_classes=["pill", "suggested-action"])
        start.connect("clicked", self._start_service)
        self.missing.set_child(start)
        spinner = Gtk.Spinner(spinning=True, halign=Gtk.Align.CENTER,
                              valign=Gtk.Align.CENTER, width_request=32)
        self.states = Gtk.Stack()
        self.states.add_named(spinner, "loading")
        self.states.add_named(body, "ready")
        self.states.add_named(self.missing, "missing")

        self.switcher = Adw.ViewSwitcher(stack=self.stack,
                                         policy=Adw.ViewSwitcherPolicy.WIDE)
        header = Adw.HeaderBar(title_widget=self.switcher)
        header.pack_start(Gtk.MenuButton(
            icon_name="open-menu-symbolic", menu_model=menu, primary=True,
            tooltip_text=_("Main menu")))
        header.pack_start(Gtk.Button(icon_name="acfm-help-symbolic", action_name="win.help",
                                     tooltip_text=_("Help")))
        header.pack_end(Gtk.Button(icon_name="emblem-system-symbolic",
                                   action_name="win.preferences",
                                   tooltip_text=_("Preferences")))
        self.bottom = Adw.ViewSwitcherBar(stack=self.stack)
        view = Adw.ToolbarView(content=self.states)
        view.add_top_bar(header)
        view.add_bottom_bar(self.bottom)
        self.set_content(view)

        medium = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 1240sp"))
        small = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 640sp"))
        title = Adw.WindowTitle(title="auto-cpufreq mod")
        for point in (medium, small):
            point.add_setter(header, "title-widget", title)
            point.add_setter(self.bottom, "reveal", True)
            for page in self.pages.values():
                for row in page.columns:
                    point.add_setter(row, "orientation", Gtk.Orientation.VERTICAL)
                    point.add_setter(row, "homogeneous", False)
            if point is small:
                point.add_setter(self.pages["power"], "orientation", Gtk.Orientation.VERTICAL)
            self.add_breakpoint(point)
        for text in self.pages["overview"].mode_bar.labels:
            small.add_setter(text, "visible", False)

        for name, handler in (("preferences", self._show_preferences),
                              ("help", self.show_help),
                              ("report", self._show_report),
                              ("about", self._show_about)):
            action = Gio.SimpleAction(name=name)
            action.connect("activate", handler)
            self.add_action(action)
        app.set_accels_for_action("win.preferences", ["<Control>comma"])
        app.set_accels_for_action("win.help", ["F1"])

        client.connect("available", self._on_available)
        client.connect("capabilities", self._on_capabilities)
        client.connect("history", lambda _c, v: self._each("on_history", v))
        client.connect("settings", lambda _c, v: self._each("show_settings", v))
        client.connect("snapshot", self._on_snapshot)
        client.connect("alert", self._on_alert)
        client.connect("failed", lambda _c, text: self.toasts.add_toast(
            Adw.Toast(title=GLib.markup_escape_text(text))))
        check_daily(self)
        # Ask for readings only while somebody can see them.
        self.connect("map", lambda *_a: self.restart_timer())
        self._shutdown = app.connect("shutdown", lambda _a: self._stop_loads())
        self.connect("unmap", lambda *_a: self._stop_timer())
        self.connect("notify::suspended", lambda *_a: self.restart_timer())

    def continue_from(self, old):
        """Take over the place and the readings of the window in the old language."""
        self.set_default_size(old.get_width(), old.get_height())
        if old.is_maximized():
            self.maximize()
        self.stack.set_visible_child_name(old.stack.get_visible_child_name())
        self.release = old.release
        self.pages["tools"].history = old.pages["tools"].history

    def _stop_loads(self):
        self.pages["tools"].stop_stress("")
        self.pages["expert"].stop()
        self.pages["control"].stop()

    def retire(self):
        self._stop_loads()
        self.get_application().disconnect(self._shutdown)
        self.client.stop()
        self.destroy()

    def _each(self, method, value):
        for page in self.pages.values():
            getattr(page, method)(value)

    # ---- readings ------------------------------------------------------

    def restart_timer(self):
        self._stop_timer()
        if self.is_suspended():
            return
        self.client.load_history()
        self.client.refresh()
        self._timer = GLib.timeout_add_seconds(self.prefs["interval"], self._tick)

    def _stop_timer(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = None

    def _tick(self):
        self.client.refresh()
        return True

    def _on_available(self, _client, available):
        if not available:
            self.pages["tools"].stop_stress(
                _("Stopped, because the readings stopped coming"))
            self.pages["expert"].stop()
            self.pages["control"].stop()
            self.states.set_visible_child_name("missing")

    def _on_capabilities(self, _client, facts):
        self.facts = facts
        self._each("on_capabilities", facts)

    def _on_snapshot(self, _client, snapshot):
        self.snapshot = snapshot
        self.states.set_visible_child_name("ready")
        self._each("on_snapshot", snapshot)
        self.conflicts, self.problems = snapshot["conflicts"], snapshot["problems"]
        self.conflict.set_title(
            _("Another program also controls the processor: {names}").format(
                names=", ".join(self.conflicts)))
        self.conflict.set_revealed(bool(self.conflicts))
        no_driver = self.problems == ["no-driver"]
        self.problem.set_title(
            _("This system does not let programs control the processor frequency")
            if no_driver else _("Some settings were not accepted by the system"))
        self.problem.set_revealed(bool(self.problems))

    def _on_alert(self, _client, alert):
        """The widget shows warnings all the time. Without it the window does."""
        def known(info):
            if info and info.get("state") == 1:  # The widget is running.
                return
            program = describe({"name": alert["program"], "kind": "user"})[0] if (
                alert["program"]) else ""
            title, text = labels.warning(alert, program)
            note = Gio.Notification.new(title)
            note.set_body(text)
            note.set_icon(Gio.ThemedIcon.new("dialog-warning-symbolic"))
            self.get_application().send_notification(alert["kind"], note)
            self.last_warning = title

        ask_shell("GetExtensionInfo", known)

    # ---- dialogs -------------------------------------------------------

    def _message(self, title, text):
        dialog = Adw.AlertDialog(heading=title, body=text)
        dialog.add_response("close", _("Close"))
        dialog.present(self)

    def _show_conflicts(self, _banner):
        names = " ".join(self.conflicts)
        self._message(
            _("Two programs at once"),
            _("They undo each other's settings. Turn the other one off with this "
              "command:") + f"\n\nsudo systemctl disable --now {names}")

    def _show_problems(self, _banner):
        if self.problems == ["no-driver"]:
            text = _("The kernel has no frequency driver here. This is normal in a "
                     "virtual machine. On a real computer, check that CPPC or "
                     "SpeedStep is enabled in the BIOS.")
        else:
            text = "\n".join(self.problems[:12])
        self._message(_("Details"), text)

    def _start_service(self, button):
        button.set_sensitive(False)

        def done(process, result):
            button.set_sensitive(True)
            try:
                ok = process.wait_check_finish(result)
            except GLib.Error:
                ok = False
            if not ok and not self.client.is_available:
                self._message(_("The service did not start"),
                              f"journalctl -u {UNIT} -e")

        try:
            process = Gio.Subprocess.new(
                ["systemctl", "enable", "--now", UNIT], Gio.SubprocessFlags.NONE)
        except GLib.Error as error:
            button.set_sensitive(True)
            self._message(_("The service did not start"), error.message)
            return
        process.wait_check_async(None, done)

    def _show_preferences(self, *_args):
        SettingsDialog(self).present(self)

    def change_language(self, name):
        if self.get_application():  # Not closed by an earlier choice.
            self.get_application().set_language(name)
        return False

    def _show_about(self, *_args):
        AboutDialog(self).present(self)

    def show_help(self, *_args):
        HelpDialog(self).present(self)

    def _show_report(self, *_args):
        ReportDialog(self).present(self)

    def open_profile(self, file):
        """Shows the comparison, as soon as the service has answered."""
        page = self.pages["automation"].profiles
        if page.settings and page.facts:
            self.stack.set_visible_child_name("automation")
            page.open_file(file)
        else:
            GLib.timeout_add(200, lambda: self.get_application() and (
                self.open_profile(file)) and False)

    def offer_update(self, release):
        self.release = release
        self.update.set_title(_("Version {version} is available.").format(
            version=release.version))
        self.update.set_revealed(True)
