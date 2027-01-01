"""System service: the only part of the program that runs as root.

It accepts a few checked commands over D-Bus. polkit decides who may send them.
"""
import argparse
import json
import logging
import signal
import subprocess
import sys

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

from . import APP_ID, BUS_NAME, INTERFACE, OBJECT_PATH, VERSION
from .core.engine import Engine
from .core.journal import RANGES
from .core.settings import InvalidSetting, SettingsStore, validate
from .hw.board import Board, load
from .hw.charge import ChargeLimit
from .hw.sysfs import Sysfs
from .ppd import PowerModes

log = logging.getLogger("auto-cpufreq-mod")

TICK_SECONDS = 2
SEARCH_PACE = 300  # Milliseconds from one driver to the next
CONFLICT_SECONDS = 30
SETTINGS_FILE = "/var/lib/auto-cpufreq-mod/settings.json"
# Services that control the same files. Two of them at once undo each other.
CONFLICTS = ("power-profiles-daemon", "tuned", "tuned-ppd", "tlp", "auto-cpufreq")

ACTION_MODE = APP_ID + ".set-mode"
ACTION_CONFIGURE = APP_ID + ".configure"
ACTION_EXPERT = APP_ID + ".expert"
ACTION_SENSORS = APP_ID + ".sensors"
EXPERT_KEYS = {"expert", "fixed", "overclock"}

def test_driver(_name):
    """Never touch the real computer with a made-up /sys."""


XML = f"""
<node>
  <interface name="{INTERFACE}">
    <method name="GetCapabilities"><arg type="s" direction="out"/></method>
    <method name="GetSnapshot"><arg type="s" direction="out"/></method>
    <method name="GetHistory"><arg type="s" direction="out"/></method>
    <method name="GetDetails"><arg type="s" direction="out"/></method>
    <method name="GetJournal">
      <arg name="range" type="s" direction="in"/><arg type="s" direction="out"/>
    </method>
    <method name="ClearJournal"/>
    <method name="GetPrograms"><arg type="s" direction="out"/></method>
    <method name="GetSettings"><arg type="s" direction="out"/></method>
    <method name="SetMode"><arg name="mode" type="s" direction="in"/></method>
    <method name="UpdateSettings"><arg name="changes" type="s" direction="in"/></method>
    <method name="TryOverclock">
      <arg name="values" type="s" direction="in"/>
      <arg name="seconds" type="i" direction="in"/>
    </method>
    <method name="FindBoardSensors"><arg name="found" type="s" direction="out"/></method>
    <signal name="SettingsChanged"><arg name="settings" type="s"/></signal>
    <signal name="Warning"><arg name="warning" type="s"/></signal>
    <property name="Version" type="s" access="read"/>
  </interface>
</node>
"""


class Service:
    def __init__(self, engine, *, use_polkit=True, conflicts=None):
        self.engine = engine
        self.use_polkit = use_polkit
        self.connection = None
        self.conflicts = []
        self._find_conflicts = conflicts or running_conflicts
        self._reported, self._warned = None, None
        self.modes = None  # In place of power-profiles-daemon
        self._search = None  # The steps of a running search
        self._tester = None  # Who runs the present trial; asked only once.
        self.check_conflicts()
        self.tick()

    def check_conflicts(self):
        found = self._find_conflicts()
        if found != self.conflicts:
            self.conflicts = found
            if found:
                log.warning("Other CPU power services are running: %s", ", ".join(found))
        return True

    def tick(self):
        try:
            problems = self.engine.tick()["problems"]
            self._warn(self.engine.alert)
            if problems != self._reported:
                self._reported = problems
                for problem in problems:
                    log.warning("Not applied: %s", problem)
        except Exception:
            log.exception("Update failed")  # The next tick tries again.
        self._publish()
        return True

    def _publish(self):
        if self.modes:
            self.modes.publish()

    def _choose(self, sender, invocation, mode):
        """The user has chosen a power mode in the settings of the desktop."""
        self._authorize(sender, ACTION_MODE, invocation,
                        lambda: self._change(invocation, {"mode": mode}))

    def _warn(self, alert):
        if alert and alert["id"] != self._warned and self.connection:
            self._warned = alert["id"]
            log.info("Warning: %s", alert["kind"])
            self.connection.emit_signal(
                None, OBJECT_PATH, INTERFACE, "Warning",
                GLib.Variant("(s)", (json.dumps(alert, ensure_ascii=False),)))

    def register(self, connection):
        self.connection = connection
        node = Gio.DBusNodeInfo.new_for_xml(XML)
        connection.register_object(
            OBJECT_PATH, node.interfaces[0], self._on_call, self._on_get, None)
        self.modes = PowerModes(
            self.engine, connection, self._choose,
            lambda sender, invocation, run: self._authorize(
                sender, ACTION_MODE, invocation, run), self.tick)

    def _on_get(self, _connection, _sender, _path, _interface, _name):
        return GLib.Variant("s", VERSION)

    def _on_call(self, _conn, sender, _path, _interface, method, params, invocation):
        try:
            if method == "GetCapabilities":
                self._reply(invocation, self.engine.capabilities())
            elif method == "GetSnapshot":
                snapshot = self.engine.snapshot()
                self._reply(invocation, {**snapshot, "conflicts": self.conflicts})
            elif method == "GetHistory":
                self._reply(invocation, list(self.engine.history))
            elif method == "GetDetails":
                self._reply(invocation, self.engine.details.read())
            elif method == "GetJournal":
                name = params.unpack()[0]
                if name not in RANGES:
                    raise InvalidSetting("range: must be day, week or month")
                self._reply(invocation, self.engine.journal.read(name))
            elif method == "ClearJournal":
                def clear():
                    self.engine.journal.clear()
                    invocation.return_value(None)
                self._authorize(sender, ACTION_CONFIGURE, invocation, clear)
            elif method == "GetPrograms":
                self._reply(invocation, self.engine.programs.read())
            elif method == "GetSettings":
                self._reply(invocation, self.engine.store.values)
            elif method == "SetMode":
                changes = validate({"mode": params.unpack()[0]})
                self._authorize(sender, ACTION_MODE, invocation,
                                lambda: self._change(invocation, changes))
            elif method == "UpdateSettings":
                changes = validate(json.loads(params.unpack()[0]))
                if changes.get("board_drivers") or changes.get("blocked_drivers"):
                    raise InvalidSetting("Only the search may choose a driver")
                risky = EXPERT_KEYS & changes.keys()
                change = lambda: self._change(invocation, changes)
                if sender == self._tester and self.engine.trial and (
                        changes.keys() == {"overclock"}):
                    change()  # Keeps or ends the trial that was allowed before.
                else:
                    self._authorize(sender, ACTION_EXPERT if risky
                                    else ACTION_CONFIGURE, invocation, change)
            elif method == "FindBoardSensors":
                self._authorize(sender, ACTION_SENSORS, invocation,
                                lambda: self._find_sensors(invocation))
            elif method == "TryOverclock":
                text, seconds = params.unpack()
                values = json.loads(text)
                attempt = lambda: self._try(sender, invocation, values, seconds)
                if sender == self._tester and self.engine.trial:
                    attempt()
                else:
                    self._authorize(sender, ACTION_EXPERT, invocation, attempt)
        except (InvalidSetting, ValueError) as error:
            self._fail(invocation, "InvalidArgs", str(error))
        except Exception as error:
            log.exception("%s failed", method)
            self._fail(invocation, "Failed", str(error))

    @staticmethod
    def _reply(invocation, value):
        text = json.dumps(value, ensure_ascii=False)
        invocation.return_value(GLib.Variant("(s)", (text,)))

    @staticmethod
    def _fail(invocation, name, message):
        invocation.return_dbus_error(f"org.freedesktop.DBus.Error.{name}", message)

    def _try(self, sender, invocation, values, seconds):
        try:
            self.engine.try_overclock(values, seconds)
        except (InvalidSetting, ValueError) as error:
            self._fail(invocation, "InvalidArgs", str(error))
        except Exception as error:
            log.exception("Trial failed")
            self._fail(invocation, "Failed", str(error))
        else:
            self._tester = sender
            invocation.return_value(None)

    def _find_sensors(self, invocation):
        """Step by step, so that the window can show how far it is."""
        if self._search:
            self._fail(invocation, "Failed", "The search is running already")
            return
        self._search = self.engine.search_sensors()

        def step():
            try:
                next(self._search)
                return True
            except StopIteration:
                self._reply(invocation, bool(self.engine.search["found"]))
            except Exception as error:
                log.exception("Search failed")
                self._fail(invocation, "Failed", str(error))
            self._search = None
            self._tell_settings()
            return False

        GLib.timeout_add(SEARCH_PACE, step)

    def _authorize(self, sender, action, invocation, allowed_now):
        if not self.use_polkit:
            allowed_now()
            return

        def done(connection, result):
            try:
                allowed, _challenge, _details = connection.call_finish(result).unpack()[0]
            except GLib.Error as error:
                log.warning("polkit check failed: %s", error.message)
                allowed = False
            if allowed:
                allowed_now()
            else:
                self._fail(invocation, "AccessDenied", "Not authorized")

        subject = ("system-bus-name", {"name": GLib.Variant("s", sender)})
        self.connection.call(
            "org.freedesktop.PolicyKit1", "/org/freedesktop/PolicyKit1/Authority",
            "org.freedesktop.PolicyKit1.Authority", "CheckAuthorization",
            # Flag 1: polkit may ask the user for a password.
            GLib.Variant("((sa{sv})sa{ss}us)", (subject, action, {}, 1, "")),
            GLib.VariantType("((bba{ss}))"),
            Gio.DBusCallFlags.NONE, 120_000, None, done)

    def _change(self, invocation, changes):
        try:
            if "mode" in changes and self.modes:
                self.modes.release_all()
            self.engine.update_settings(changes)
        except InvalidSetting as error:
            self._fail(invocation, "InvalidArgs", str(error))
            return
        except Exception as error:
            log.exception("Settings change failed")
            self._fail(invocation, "Failed", str(error))
            return
        invocation.return_value(None)
        self._tell_settings()

    def _tell_settings(self):
        text = json.dumps(self.engine.store.values, ensure_ascii=False)
        self.connection.emit_signal(
            None, OBJECT_PATH, INTERFACE, "SettingsChanged",
            GLib.Variant("(s)", (text,)))
        self._publish()


def running_conflicts():
    units = [f"{name}.service" for name in CONFLICTS]
    try:
        result = subprocess.run(
            ["systemctl", "is-active", *units],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return []
    states = result.stdout.split()
    return [name for name, state in zip(CONFLICTS, states) if state == "active"]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="auto-cpufreq-mod-daemon")
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument(
        "--test-root", metavar="DIR",
        help="use a made-up /sys and /proc from DIR on the session bus")
    parser.add_argument("--charge-fully", action="store_true",
                        help="take back the charge limit and leave")
    args = parser.parse_args(argv)
    if args.charge_fully:
        limit = ChargeLimit(Sysfs(args.test_root or "/"))
        limit.used = True
        limit.apply(0)
        return 0
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    testing = args.test_root is not None
    settings = f"{args.test_root}/settings.json" if testing else SETTINGS_FILE
    fs = Sysfs(args.test_root or "/")
    engine = Engine(SettingsStore(settings), fs,
                    board=Board(fs, test_driver if testing else load))
    service = Service(engine, use_polkit=not testing,
                      conflicts=(lambda: []) if testing else None)
    log.info("%s, driver %s", engine.cpu.model or "Unknown CPU",
             engine.cpu.driver or "none")

    loop = GLib.MainLoop()
    exit_code = [0]

    def lost(_connection, _name):
        log.error("Cannot use the D-Bus name %s", BUS_NAME)
        exit_code[0] = 1
        loop.quit()

    Gio.bus_own_name(
        Gio.BusType.SESSION if testing else Gio.BusType.SYSTEM, BUS_NAME,
        Gio.BusNameOwnerFlags.DO_NOT_QUEUE,
        lambda connection, _name: service.register(connection), None, lost)
    GLib.timeout_add_seconds(TICK_SECONDS, service.tick)
    GLib.timeout_add_seconds(CONFLICT_SECONDS, service.check_conflicts)
    for number in (signal.SIGTERM, signal.SIGINT):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, number, loop.quit)
    try:
        loop.run()
    finally:
        for problem in engine.close():
            log.warning("Not restored: %s", problem)
    return exit_code[0]


if __name__ == "__main__":
    sys.exit(main())
