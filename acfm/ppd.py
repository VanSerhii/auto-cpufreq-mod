"""Answers in place of power-profiles-daemon, so that the power mode in the settings of
the desktop controls this program.

Same names, objects and rules as the original: https://gitlab.freedesktop.org/upower/
power-profiles-daemon. A program may hold a mode until it ends, releases it, or the
user chooses a mode.
"""
import logging

from gi.repository import Gio, GLib

from . import VERSION

log = logging.getLogger("auto-cpufreq-mod")

NAMES = {"org.freedesktop.UPower.PowerProfiles": "/org/freedesktop/UPower/PowerProfiles",
         "net.hadess.PowerProfiles": "/net/hadess/PowerProfiles"}  # Before version 0.20
PROFILES = ("power-saver", "balanced", "performance")
PROPERTIES = "org.freedesktop.DBus.Properties"
MOST_HOLDS = 64
XML = """
<node>
  <interface name="{name}">
    <method name="HoldProfile">
      <arg name="profile" type="s" direction="in"/><arg name="reason" type="s" direction="in"/>
      <arg name="application_id" type="s" direction="in"/>
      <arg name="cookie" type="u" direction="out"/>
    </method>
    <method name="ReleaseProfile"><arg name="cookie" type="u" direction="in"/></method>
    <signal name="ProfileReleased"><arg name="cookie" type="u"/></signal>
    <property name="ActiveProfile" type="s" access="readwrite"/>
    <property name="PerformanceInhibited" type="s" access="read"/>
    <property name="PerformanceDegraded" type="s" access="read"/>
    <property name="Profiles" type="aa{{sv}}" access="read"/>
    <property name="Actions" type="as" access="read"/>
    <property name="ActiveProfileHolds" type="aa{{sv}}" access="read"/>
    <property name="Version" type="s" access="read"/>
  </interface>
</node>
"""


def active(snapshot):
    return snapshot["profile"].replace("-battery", "") or "balanced"


def values(engine):
    """The properties, as GLib.Variant."""
    snapshot = engine.snapshot()
    now = active(snapshot)
    hot = now == "performance" and snapshot["guard"]["active"]
    text = lambda value: GLib.Variant("s", value)
    return {
        "ActiveProfile": text(now),
        "PerformanceInhibited": text(""),
        "PerformanceDegraded": text("high-operating-temperature" if hot else ""),
        "Profiles": GLib.Variant("aa{sv}", [
            {"Profile": text(name), "Driver": text("auto-cpufreq-mod"),
             "CpuDriver": text("auto-cpufreq-mod")} for name in PROFILES]),
        "Actions": GLib.Variant("as", []),
        "ActiveProfileHolds": GLib.Variant("aa{sv}", [
            {"ApplicationId": text(hold["app"]), "Profile": text(hold["profile"]),
             "Reason": text(hold["reason"])} for hold in engine.holds.values()]),
        "Version": text(VERSION),
    }


class PowerModes:
    """choose(sender, invocation, mode) and allow(sender, invocation, run) belong to the
    service: they ask polkit first."""

    def __init__(self, engine, connection, choose, allow, changed):
        self.engine, self.connection = engine, connection
        self._choose, self._allow, self._changed = choose, allow, changed
        self._watches = {}  # cookie: (who, watch, interface)
        self._cookie = 0
        self._shown = values(engine)
        for name, path in NAMES.items():
            node = Gio.DBusNodeInfo.new_for_xml(XML.format(name=name))
            # Without a setter, a change arrives as a call. Only a call can wait for polkit.
            connection.register_object(path, node.interfaces[0], self._on_call, self._on_get,
                                       None)
            # In a queue: another service that still has the name may leave later.
            Gio.bus_own_name_on_connection(connection, name, Gio.BusNameOwnerFlags.NONE,
                                           None, None)

    def _on_get(self, _connection, _sender, _path, _interface, name):
        return values(self.engine)[name]

    def _on_call(self, _connection, sender, _path, interface, method, params, invocation):
        given = params.unpack()
        if interface == PROPERTIES:
            if method != "Set" or given[1] != "ActiveProfile" or given[2] not in PROFILES:
                self._refuse(invocation, "Unknown power mode")
                return
            self._choose(sender, invocation, given[2])
        elif method == "HoldProfile":
            profile, reason, app = given
            if profile not in ("power-saver", "performance"):
                self._refuse(invocation, "Only power-saver and performance can be held")
            elif len(self._watches) >= MOST_HOLDS:
                self._refuse(invocation, "Too many holds")
            else:
                self._allow(sender, invocation, lambda: self._hold(
                    sender, invocation, interface, profile, reason[:200], app[:200]))
        elif method == "ReleaseProfile":
            cookie = given[0]
            if self._watches.get(cookie, ("",))[0] != sender:
                self._refuse(invocation, "No hold with this cookie")
                return
            self._drop(cookie)
            invocation.return_value(None)
            self._changed()

    @staticmethod
    def _refuse(invocation, message):
        invocation.return_dbus_error("org.freedesktop.DBus.Error.InvalidArgs", message)

    def _hold(self, sender, invocation, interface, profile, reason, app):
        self._cookie += 1
        cookie = self._cookie
        self.engine.holds[cookie] = {"profile": profile, "reason": reason, "app": app}

        def gone(_connection, _name):
            if cookie in self._watches:
                self._drop(cookie)
                self._changed()

        self._watches[cookie] = (sender, Gio.bus_watch_name_on_connection(
            self.connection, sender, Gio.BusNameWatcherFlags.NONE, None, gone), interface)
        log.info("%s holds %s: %s", app or sender, profile, reason)
        invocation.return_value(GLib.Variant("(u)", (cookie,)))
        self._changed()

    def _drop(self, cookie):
        Gio.bus_unwatch_name(self._watches.pop(cookie)[1])
        self.engine.holds.pop(cookie, None)

    def release_all(self):
        """The user has chosen a mode, and that comes first."""
        for cookie, (owner, _watch, interface) in list(self._watches.items()):
            self._drop(cookie)
            self.connection.emit_signal(owner, NAMES[interface], interface, "ProfileReleased",
                                        GLib.Variant("(u)", (cookie,)))

    def publish(self):
        """Tells the desktop what has changed since the last time."""
        now = values(self.engine)
        changed = {name: value for name, value in now.items()
                   if not value.equal(self._shown[name])}
        self._shown = now
        if changed:
            for name, path in NAMES.items():
                self.connection.emit_signal(None, path, PROPERTIES, "PropertiesChanged",
                                            GLib.Variant("(sa{sv}as)", (name, changed, [])))
