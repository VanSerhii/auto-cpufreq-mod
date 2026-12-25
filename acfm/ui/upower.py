"""The history of the battery that Ubuntu itself keeps (UPower). Read only."""
import os

from gi.repository import Gio, GLib

NAME, FOLDER = "org.freedesktop.UPower", "/org/freedesktop/UPower/devices/battery_"
CHARGING, DISCHARGING = 1, 2


def device_path(name):
    return FOLDER + "".join(c if c.isascii() and c.isalnum() else "_" for c in name)


def history(name, kind, seconds, points, done):
    """done([(time, value, state), …]), the oldest first. Empty without UPower."""
    def finished(connection, result):
        try:
            rows = connection.call_finish(result).unpack()[0]
        except GLib.Error:
            rows = []
        done(sorted(r for r in rows if r[0] > 0 and r[2] != 0))

    def connected(_source, result):
        try:
            connection = Gio.bus_get_finish(result)
        except GLib.Error:
            done([])
            return
        connection.call(
            NAME, device_path(name), f"{NAME}.Device", "GetHistory",
            GLib.Variant("(suu)", (kind, seconds, points)), GLib.VariantType("(a(udu))"),
            Gio.DBusCallFlags.NONE, 5000, None, finished)

    test = os.environ.get("ACFM_BUS") == "session"
    Gio.bus_get(Gio.BusType.SESSION if test else Gio.BusType.SYSTEM, None, connected)


def usual_draw(rows):
    """Average watts on battery, each moment as heavy as it lasted."""
    total = seconds = 0.0
    for (start, watts, state), (end, _w, _s) in zip(rows, rows[1:]):
        # Longer steps are nights and pauses, not one reading.
        if state == DISCHARGING and watts > 0.5 and 0 < end - start <= 7200:
            total += watts * (end - start)
            seconds += end - start
    return total / seconds if seconds >= 300 else None
