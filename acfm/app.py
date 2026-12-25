"""The window. It runs as the normal user and never asks for root itself."""
import os
import sys

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk

from . import APP_ID, VERSION

PROGRAM = "/usr/bin/auto-cpufreq-mod"


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.HANDLES_OPEN)
        self.window = None
        self.again = False
        self.set_version(VERSION)
        close = Gio.SimpleAction(name="quit")
        close.connect("activate", lambda *_a: self.quit())
        self.add_action(close)
        self.set_accels_for_action("app.quit", ["<Control>q"])

    def do_startup(self):
        Adw.Application.do_startup(self)
        icons = os.environ.get("ACFM_ICONS")
        if icons:
            Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(icons)

    def do_activate(self):
        # GTK keeps one running copy, so a second start only raises the window.
        if self.window is None:
            from .ui import language
            from .ui.palettes import PaletteManager
            from .ui.prefs import UiPrefs
            self.prefs = UiPrefs()
            language.use(self.prefs["language"])
            self.palettes = PaletteManager(Gdk.Display.get_default())
            self.palettes.set_scheme(self.prefs["scheme"])
            self.palettes.set_palette(self.prefs["palette"])
            self.palettes.set_opacity(self.prefs["window_opacity"])
            self._open_window()
            self.window.maximize()
        self.window.present()

    def do_open(self, files, _count, _hint):
        """A profile that was opened in the file manager."""
        self.activate()
        self.window.open_profile(files[0])

    def _open_window(self):
        from .ui.client import Client
        from .ui.window import Window
        client = Client()
        self.window = Window(self, client, self.prefs, self.palettes)
        client.start()

    def open_again(self):
        """After an update: leave, and let main() start the new version."""
        self.again = True
        self.quit()

    def reset_look(self):
        self.prefs.reset()
        self.palettes.set_scheme(self.prefs["scheme"])
        self.palettes.set_palette(self.prefs["palette"])
        self.palettes.set_opacity(self.prefs["window_opacity"])
        self.set_language(self.prefs["language"])

    def set_language(self, name):
        """Build the window again, because its texts are read only once."""
        from .ui import language
        self.prefs["language"] = name
        language.use(name)
        old = self.window
        self._open_window()
        self.window.continue_from(old)
        self.window.present()
        old.retire()
        self.window._show_preferences()  # Where the user was a moment ago.


def main():
    from . import cli
    if any(arg.split("=")[0] in cli.OPTIONS for arg in sys.argv[1:]):
        return cli.main(sys.argv[1:])
    from .core.report import remember_errors
    remember_errors()
    app = Application()
    code = app.run(sys.argv)
    if app.again:
        os.execv(PROGRAM, [PROGRAM])
    return code


if __name__ == "__main__":
    sys.exit(main())
