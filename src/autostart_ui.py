import sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

if "--minimized" in sys.argv:
    def _hide_on_boot():
        for w in Gtk.Window.list_toplevels():
            if isinstance(w, Gtk.Window):
                w.hide()
        return False
    GLib.timeout_add(300, _hide_on_boot)
