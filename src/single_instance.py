import os, fcntl
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

CACHE_DIR = os.path.expanduser("~/.cache")
os.makedirs(CACHE_DIR, exist_ok=True)
LOCK_FILE = os.path.join(CACHE_DIR, "auto-cpufreq-gui.lock")
RAISE_SIG = os.path.join(CACHE_DIR, "auto-cpufreq-raise.sig")

_lock_fd = open(LOCK_FILE, "w")
try:
    fcntl.flock(_lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
except (IOError, BlockingIOError):
    try:
        open(RAISE_SIG, "w").write("1")
    except Exception:
        pass
    os._exit(0)

def _check_raise():
    if os.path.exists(RAISE_SIG):
        try:
            os.remove(RAISE_SIG)
        except Exception:
            pass
        for win in Gtk.Window.list_toplevels():
            if isinstance(win, Gtk.Window):
                win.show()
                win.deiconify()
                win.present()
    return True

GLib.timeout_add(250, _check_raise)
