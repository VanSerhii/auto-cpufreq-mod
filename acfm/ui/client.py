"""Connection to the system service. Nothing here blocks the window."""
import json
import os

from gi.repository import Gio, GLib, GObject

from .. import BUS_NAME, INTERFACE, OBJECT_PATH


class Client(GObject.Object):
    __gsignals__ = {
        "available": (GObject.SignalFlags.RUN_FIRST, None, (bool,)),
        "alert": (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        "capabilities": (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        "history": (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        "settings": (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        "snapshot": (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        "refused": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "failed": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    def __init__(self):
        super().__init__()
        self.connection = None
        self.settings = {}
        self.is_available = None
        self._busy, self._facts = False, {}
        self._watch = self._signal = 0

    def start(self):
        test = os.environ.get("ACFM_BUS") == "session"
        # AUTO_START: D-Bus starts the service if it is installed but stopped.
        self._watch = Gio.bus_watch_name(
            Gio.BusType.SESSION if test else Gio.BusType.SYSTEM, BUS_NAME,
            Gio.BusNameWatcherFlags.AUTO_START, self._appeared, self._vanished)

    def stop(self):
        """Say nothing more, because the window of this client is closing."""
        Gio.bus_unwatch_name(self._watch)
        if self.connection:
            self.connection.signal_unsubscribe(self._signal)
            self.connection.signal_unsubscribe(self._warnings)
        self.connection, self.is_available = None, False

    def _appeared(self, connection, _name, _owner):
        if self.connection is None:
            self._signal = connection.signal_subscribe(
                BUS_NAME, INTERFACE, "SettingsChanged", OBJECT_PATH, None,
                Gio.DBusSignalFlags.NONE, self._on_settings_signal)
            self._warnings = connection.signal_subscribe(
                BUS_NAME, INTERFACE, "Warning", OBJECT_PATH, None, Gio.DBusSignalFlags.NONE,
                lambda *args: self.emit("alert", json.loads(args[5].unpack()[0])))
        self.connection = connection
        self.is_available = True
        self.emit("available", True)
        self.load_capabilities()
        self.load_history()
        self._call("GetSettings", None, self._got_settings)
        self.refresh()

    def _vanished(self, _connection, _name):
        self.is_available = False
        self._busy = False
        self.emit("available", False)

    def _on_settings_signal(self, _conn, _sender, _path, _iface, _signal, params):
        self._got_settings(json.loads(params.unpack()[0]))
        self.refresh()

    def _got_settings(self, values):
        self.settings = values
        self.emit("settings", values)

    def load_capabilities(self):
        def got(facts):
            self._facts = facts
            self.emit("capabilities", facts)

        self._call("GetCapabilities", None, got)

    def load_history(self):
        if self.is_available:
            self._call("GetHistory", None, lambda v: self.emit("history", v))

    def load_details(self, done):
        """All sensors. Asked only while a page that shows them is open."""
        if self.is_available:
            self._call("GetDetails", None, done, lambda _error: None)

    def load_programs(self, done):
        if self.is_available:
            self._call("GetPrograms", None, done, lambda _error: None)

    def load_journal(self, name, done):
        if self.is_available:
            self._call("GetJournal", GLib.Variant("(s)", (name,)), done, lambda _error: None)

    def clear_journal(self, done):
        self._call("ClearJournal", None, done, self._change_failed)

    def find_board_sensors(self, done):
        """done(True) if a driver was found, done(None) if it was refused."""
        def got(found):
            if found:
                self.load_capabilities()
            done(found)

        def refused(error):
            self._change_failed(error)
            done(None)

        self._call("FindBoardSensors", None, got, refused)

    def refresh(self):
        if not self.is_available or self._busy:
            return
        self._busy = True

        def got(value):
            self._busy = False
            # All pages share these facts, so each sees the present limit.
            self._facts.update(value.get("power", {}))
            self.emit("snapshot", value)

        def failed(_error):
            self._busy = False

        self._call("GetSnapshot", None, got, failed)

    def set_mode(self, mode):
        self._call("SetMode", GLib.Variant("(s)", (mode,)), None, self._change_failed)

    def update(self, **changes):
        self._call("UpdateSettings", GLib.Variant("(s)", (json.dumps(changes),)),
                   None, self._change_failed)

    def apply_profile(self, changes, done):
        """All at once or nothing. done() only if the service has accepted it."""
        self._call("UpdateSettings", GLib.Variant("(s)", (json.dumps(changes),)),
                   lambda _v: done(), self._change_failed)

    def try_overclock(self, values, seconds, done, failed):
        """In force only for these seconds, unless kept with update()."""
        def refused(error):
            self._change_failed(error)
            failed()

        self._call("TryOverclock", GLib.Variant("(si)", (json.dumps(values), seconds)),
                   lambda _v: done(), refused)

    def _change_failed(self, error):
        # Show the values that are really in force again.
        self.emit("settings", self.settings)
        self.emit("refused")
        name = Gio.DBusError.get_remote_error(error) or ""
        if not name.endswith("AccessDenied"):  # The user cancelled: say nothing.
            Gio.DBusError.strip_remote_error(error)
            self.emit("failed", error.message)

    def _call(self, method, params, done, failed=None):
        if self.connection is None:
            return

        def finished(connection, result):
            try:
                reply = connection.call_finish(result)
            except GLib.Error as error:
                if failed and self.connection:
                    failed(error)
                return
            if done and self.connection:
                values = reply.unpack()
                done(json.loads(values[0]) if values else None)

        # Two minutes, because the user may be typing a password.
        self.connection.call(
            BUS_NAME, OBJECT_PATH, INTERFACE, method, params, None,
            Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 130_000, None, finished)
