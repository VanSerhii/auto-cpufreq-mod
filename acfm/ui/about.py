"""About the program: version, updates, reports, reset and who made it."""
import os
import subprocess
import threading
import time
from gettext import gettext as _

from gi.repository import Adw, GLib, Gtk

from .. import APP_ID, VERSION, source
from ..core import updates
from ..core.settings import DEFAULTS
from ..hw.boards import BOARDS
from ..hw.laptops import FANS as LAPTOP_FANS
from .report import ReportDialog

PAGE = f"https://github.com/{updates.REPO}"
HELPER = "/usr/libexec/auto-cpufreq-mod-update"
DAY = 86400


def in_background(work, done):
    """done(result, error) in the main thread."""
    def run():
        try:
            result, error = work(), None
        except (OSError, ValueError, subprocess.SubprocessError) as problem:
            result, error = None, problem
        GLib.idle_add(lambda: done(result, error) and False)

    threading.Thread(target=run, daemon=True).start()


class Updater(Adw.PreferencesGroup):
    """Checks, downloads and installs, each only after a click."""

    def __init__(self, window):
        super().__init__(title=_("Updates"))
        self.window, self.release = window, window.release
        self.state = Adw.ActionRow(title=_("Version {version}").format(version=VERSION),
                                   subtitle=_("Asks only GitHub and sends nothing about you."))
        self.state.set_subtitle_lines(0)
        self.button = Gtk.Button(valign=Gtk.Align.CENTER)
        self.button.connect("clicked", lambda _b: self.action())
        self.state.add_suffix(self.button)
        self.add(self.state)
        self.bar = Gtk.ProgressBar(visible=False, margin_top=10)
        self.news = Adw.ExpanderRow(title=_("What is new"), visible=False)
        self.words = Gtk.Label(wrap=True, xalign=0, selectable=True, margin_top=12,
                               margin_bottom=12, margin_start=14, margin_end=14)
        self.news.add_row(self.words)
        self.add(self.news)
        daily = Adw.SwitchRow(title=_("Look for a new version once a day"),
                              active=window.prefs["check_updates"])
        daily.connect("notify::active", lambda row, _p: window.prefs.__setitem__(
            "check_updates", row.get_active()))
        self.add(daily)
        self.daily = daily
        # Only in packages of a release, because they hold the key.
        self.system = Adw.SwitchRow(title=_("Together with the updates of Ubuntu"), active=(
            source.is_on()), visible=source.offered())
        self.system.set_subtitle_lines(0)
        self._system_watch = self.system.connect("notify::active", self._on_system)
        self.add(self.system)
        self._show_system()
        self.add(self.bar)
        self._offer() if self.release else self._show(_("Check"), self.check)

    def _show(self, label, action, text=None, busy=False):
        self.button.set_label(label)
        self.button.set_sensitive(not busy)
        self.action = action
        if text is not None:
            self.state.set_subtitle(GLib.markup_escape_text(text))

    def _show_system(self, text=""):
        on = source.is_on()
        with self.system.handler_block(self._system_watch):
            self.system.set_active(on)
        self.system.set_sensitive(True)
        self.system.set_subtitle(GLib.markup_escape_text(text or (
            _("New versions appear in Software Updater, and “sudo apt upgrade” installs them, "
              "too.") if on else
            _("Adds the page on GitHub to the sources of Ubuntu. Asks for your password."))))
        self.daily.set_visible(not on)  # Ubuntu looks for it then.

    def _on_system(self, row, _property):
        wanted = "on" if row.get_active() else "off"
        row.set_sensitive(False)
        row.set_subtitle(_("One moment…"))

        def done(result, error):
            text = ""
            if error or result.returncode not in (0, 126, 127):  # Those: no password.
                lines = [] if error else result.stdout.strip().splitlines()
                text = _("Not changed: {reason}").format(
                    reason=error or (lines[0] if lines else result.returncode))
            self._show_system(text)

        in_background(lambda: subprocess.run(
            ["pkexec", source.HELPER, wanted], stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, timeout=300), done)

    def check(self):
        self._show(_("Check"), self.check, _("Asking GitHub…"), busy=True)

        def done(release, error):
            if error:
                self._show(_("Check"), self.check, _("Could not check: {reason}").format(
                    reason=getattr(error, "reason", None) or error))
            elif release is None:
                self._show(_("Check"), self.check, _("This is the newest version."))
            else:
                self.release = self.window.release = release
                self._offer()

        in_background(updates.check, done)

    def _offer(self):
        text = _("Version {version} is available.").format(version=self.release.version)
        self.words.set_label(self.release.notes)
        self.news.set_visible(bool(self.release.notes))
        self.button.add_css_class("suggested-action")
        if self.release.url and os.path.exists(HELPER):
            self._show(_("Install"), self.install, text)
        else:
            self._show(_("Open the page"), lambda: Gtk.UriLauncher(
                uri=self.release.page).launch(self.window, None, None), text)

    def install(self):
        release = self.release
        folder = os.path.join(GLib.get_user_cache_dir(), "auto-cpufreq-mod")
        self.bar.set_visible(True)
        self._show(_("Install"), self.install, _("Downloading…"), busy=True)
        progress = lambda part: GLib.idle_add(
            lambda: self.bar.set_fraction(min(1, part)) and False)

        def work():
            path = updates.download(release, folder, progress)
            GLib.idle_add(lambda: self._show(
                _("Install"), self.install, _("Installing…"), busy=True) and False)
            try:
                return subprocess.run(["pkexec", HELPER, path, release.sha256],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      text=True, timeout=900)
            finally:
                os.unlink(path)

        def done(result, error):
            self.bar.set_visible(False)
            if error:
                reason = (_("the file is damaged") if str(error) == "checksum"
                          else getattr(error, "reason", None) or error)
            elif result.returncode == 0:
                self.window.release = None
                self._show(_("Open again"), self.window.get_application().open_again, _(
                    "Installed. Open the program again. For a new widget, log out and "
                    "in once."))
                return
            elif result.returncode in (126, 127):  # The password was not given.
                self._offer()
                return
            else:
                lines = result.stdout.strip().splitlines()
                reason = lines[-1] if lines else result.returncode
            self._show(_("Install"), self.install,
                       _("Not installed: {reason}").format(reason=reason))

        in_background(work, done)


class AboutDialog(Adw.Dialog):
    def __init__(self, window):
        super().__init__(title=_("About auto-cpufreq mod"), content_width=640,
                         content_height=820)
        self.window = window
        page = Adw.PreferencesPage()

        head = Adw.PreferencesGroup()
        banner = Gtk.Box(spacing=18, css_classes=["about-banner"])
        banner.append(Gtk.Image(icon_name=APP_ID, pixel_size=84))
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True,
                        valign=Gtk.Align.CENTER)
        words.append(Gtk.Label(label="auto-cpufreq mod", xalign=0, css_classes=["title-1"]))
        words.append(Gtk.Label(
            label=_("Processor modes, temperature and power for Intel and AMD"),
            xalign=0, wrap=True))
        words.append(Gtk.Label(label=_("Version {version}, by {author}").format(
            version=VERSION, author="VanSerhii"), xalign=0, css_classes=["dim-label"]))
        banner.append(words)
        head.add(banner)
        page.add(head)

        self.updater = Updater(window)
        page.add(self.updater)

        more = Adw.PreferencesGroup(title=_("Help and feedback"))
        for title, subtitle, icon, action in (
            (_("Help"), _("Every page explained with pictures"), "acfm-help-symbolic",
             lambda: window.show_help()),
            (_("Report a problem"), _("You see the whole report before you send it"),
             "acfm-report-symbolic", lambda: ReportDialog(window).present(window)),
            (_("Page on GitHub"), PAGE.removeprefix("https://"), "acfm-link-symbolic",
             lambda: Gtk.UriLauncher(uri=PAGE).launch(window, None, None)),
        ):
            row = Adw.ActionRow(title=title, subtitle=subtitle, activatable=True)
            row.add_prefix(Gtk.Image(icon_name=icon))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, run=action: run())
            more.add(row)
        page.add(more)

        reset = Adw.PreferencesGroup(title=_("Reset"))
        row = Adw.ActionRow(title=_("All settings as after the installation"), subtitle=_(
            "Modes, limits, the expert section, the look and the widget."))
        button = Gtk.Button(label=_("Reset…"), valign=Gtk.Align.CENTER,
                            css_classes=["destructive-action"])
        button.connect("clicked", self._ask_reset)
        row.add_suffix(button)
        reset.add(row)
        page.add(reset)

        legal = Adw.PreferencesGroup(title=_("Origin and licence"))
        legal.add(Gtk.Label(wrap=True, xalign=0, selectable=True, use_markup=True, label=(
            "© 2026 VanSerhii. GPL-3.0-or-later.\n\n" + _(
                "This program is written from scratch. The idea came from {link} by Adnan "
                "Hodzic.").format(link='<a href="https://github.com/AdnanHodzic/'
                                       'auto-cpufreq">auto-cpufreq</a>') + "\n\n" + _(
                "What the sensors of {count} boards measure is known from {link}, "
                "MPL-2.0.").format(count=len({n for b in BOARDS.values() for n in b}), link=
                                   '<a href="https://github.com/LibreHardwareMonitor/'
                                   'LibreHardwareMonitor">LibreHardwareMonitor</a>')
            + "\n\n" + _(
                "Where {count} laptops tell the speed of their fan is known from {link}, "
                "GPL-3.0.").format(count=len(LAPTOP_FANS), link=
                                   '<a href="https://github.com/nbfc-linux/'
                                   'nbfc-linux">NBFC-Linux</a>')
            + "\n\n" + _(
                "Free software without any warranty. The project is independent of "
                "Intel, AMD, Canonical and GNOME; the names belong to their owners."))))
        page.add(legal)

        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)

    def _ask_reset(self, _button):
        dialog = Adw.AlertDialog(heading=_("Reset all settings?"), body=_(
            "Modes, limits, the expert section, the look and the widget."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("reset", _("Reset"))
        dialog.set_response_appearance("reset", Adw.ResponseAppearance.DESTRUCTIVE)

        def answered(_dialog, answer):
            if answer == "reset":
                self.force_close()
                self.window.client.update(**DEFAULTS)
                self.window.get_application().reset_look()

        dialog.connect("response", answered)
        dialog.present(self)


def check_daily(window):
    """Quietly, and only if the user has switched it on."""
    prefs = window.prefs
    if source.is_on():
        return  # Ubuntu tells about new versions.
    if not prefs["check_updates"] or time.time() - prefs["checked_at"] < DAY:
        return

    def done(release, error):
        if error:
            return  # Next time.
        prefs["checked_at"] = int(time.time())
        if release:
            window.offer_update(release)

    in_background(updates.check, done)
