"""UPower with an invented day of a laptop, on the session bus."""
import math
import time

from gi.repository import Gio, GLib

XML = """<node><interface name="org.freedesktop.UPower.Device"><method name="GetHistory">
<arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="u" direction="in"/>
<arg type="a(udu)" direction="out"/></method></interface></node>"""


def day(kind):
    now, rows, level = time.time(), [], 71.0
    for index in range(280):
        hour = index / 280 * 24
        charging = 7 < hour < 9.5 or hour > 23
        level += 0.42 * (100 - level) / 8 if charging else -0.42 * (
            1 if 9.5 < hour < 13 or 18 < hour < 23 else 0.12)
        level = max(9, min(100, level))
        value = level if kind == "charge" else 20 if charging else 8 + math.sin(index)
        rows.append((int(now - 86400 + index * 308), value, 1 if charging else 2))
    return [(int(now), 0.0, 0), *reversed(rows)]  # The newest first, as the real one.


def call(_bus, _sender, _path, _interface, _method, args, invocation):
    invocation.return_value(GLib.Variant("(a(udu))", (day(args.unpack()[0]),)))


def acquired(bus, _name):
    for name in ("BAT0", "BAT1"):
        bus.register_object(f"/org/freedesktop/UPower/devices/battery_{name}",
                            Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], call, None, None)


Gio.bus_own_name(Gio.BusType.SESSION, "org.freedesktop.UPower", 0, acquired, None, None)
GLib.MainLoop().run()
