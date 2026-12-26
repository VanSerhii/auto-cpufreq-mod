"""The power mode of the desktop, as GNOME 50 and other programs use it over D-Bus."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from acfm import daemon, source
from acfm.core.engine import asked_for, charge_level
from acfm.ui.labels import reason
from machines import MACHINES, build, put
from test_engine import machine  # noqa: F401

ROOT = Path(__file__).parent.parent
BATTERY = "sys/class/power_supply/BAT0"
CLIENT = '''
import json, subprocess, sys, time
from pathlib import Path
sys.path[:0] = [{root!r}, {root!r} + "/tests"]
from gi.repository import Gio, GLib
root = Path(sys.argv[1])
server = subprocess.Popen([sys.executable, {root!r} + "/tests/fake_daemon.py",
                           "--test-root", str(root)])
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
NEW, OLD = "org.freedesktop.UPower.PowerProfiles", "net.hadess.PowerProfiles"
PROPERTIES = "org.freedesktop.DBus.Properties"
loop = GLib.MainContext.default()

def call(method, params=None, name=NEW, interface=None, on=bus):
    return on.call_sync(name, "/" + name.replace(".", "/"), interface or name, method, params,
                        None, 0, 5000).unpack()

def read(what, name=NEW):
    return call("Get", GLib.Variant("(ss)", (name, what)), name, PROPERTIES)[0]

def choose(mode, name=NEW):
    call("Set", GLib.Variant("(ssv)", (name, "ActiveProfile", GLib.Variant("s", mode))), name,
         PROPERTIES)

def hold(profile, on=bus):
    return call("HoldProfile", GLib.Variant("(sss)", (profile, "why", "org.x.Game")), on=on)[0]

def until(check):
    end = time.time() + 8
    while not check():
        assert time.time() < end, "never happened"
        loop.iteration(False)
        time.sleep(0.02)

def refused(run):
    try:
        run()
    except GLib.Error:
        return True

saved = lambda: json.loads((root / "settings.json").read_text())["mode"]
try:
    def there():
        try:
            return read("ActiveProfile", OLD)
        except GLib.Error:
            pass
    until(there)
    seen, released = [], []
    bus.signal_subscribe(None, PROPERTIES, "PropertiesChanged", None, NEW, 0,
                         lambda *a: seen.append(a[-1].unpack()[1]))
    bus.signal_subscribe(None, NEW, "ProfileReleased", None, None, 0,
                         lambda *a: released.append(a[-1].unpack()[0]))
    whole = call("GetAll", GLib.Variant("(s)", (NEW,)), interface=PROPERTIES)[0]
    assert set(whole) == {{"ActiveProfile", "PerformanceInhibited", "PerformanceDegraded",
                           "Profiles", "Actions", "ActiveProfileHolds", "Version"}}
    assert [p["Profile"] for p in whole["Profiles"]] == ["power-saver", "balanced", "performance"]
    assert whole["ActiveProfile"] == "balanced"
    for name, mode in ((NEW, "performance"), (OLD, "power-saver"), (NEW, "balanced")):
        choose(mode, name)
        assert read("ActiveProfile") == read("ActiveProfile", OLD) == mode == saved()
    until(lambda: [s["ActiveProfile"] for s in seen if "ActiveProfile" in s] == [
        "performance", "power-saver", "balanced"])
    assert refused(lambda: choose("fast")) and saved() == "balanced"
    assert refused(lambda: hold("balanced"))
    assert refused(lambda: call("Set", GLib.Variant("(ssv)", (NEW, "Version",
                                GLib.Variant("s", "9"))), interface=PROPERTIES))
    # Held modes: saving wins, and the end of a program ends its wish.
    fast = hold("performance")
    assert read("ActiveProfile") == "performance" and saved() == "balanced"
    assert read("ActiveProfileHolds") == [
        {{"ApplicationId": "org.x.Game", "Profile": "performance", "Reason": "why"}}]
    address = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION)
    other = Gio.DBusConnection.new_for_address_sync(
        address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
        | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
    slow = hold("power-saver", other)
    assert read("ActiveProfile") == "power-saver"
    assert refused(lambda: call("ReleaseProfile", GLib.Variant("(u)", (slow,))))
    other.close_sync()
    until(lambda: read("ActiveProfile") == "performance")
    call("ReleaseProfile", GLib.Variant("(u)", (fast,)))
    assert read("ActiveProfile") == "balanced" and not read("ActiveProfileHolds")
    # The user comes first.
    fast = hold("performance")
    choose("power-saver")
    assert read("ActiveProfile") == "power-saver" and not read("ActiveProfileHolds")
    until(lambda: released == [fast])
    for _i in range(64):
        hold("performance")
    assert refused(lambda: hold("performance"))
    print("ALL DONE")
finally:
    server.terminate()
    server.wait()
'''


@pytest.mark.skipif(not shutil.which("dbus-run-session"), reason="dbus is not installed")
def test_the_desktop_controls_the_mode(tmp_path):
    build(tmp_path, **MACHINES["intel-hwp-laptop"])
    put(tmp_path, "sys/class/power_supply/AC/online", 1)
    out = subprocess.run(
        ["dbus-run-session", "--", sys.executable, "-B", "-c",
         CLIENT.format(root=str(ROOT)), str(tmp_path)], capture_output=True, text=True,
        timeout=60)
    assert "ALL DONE" in out.stdout, out.stdout + out.stderr


def test_what_is_asked_for():
    fast, slow = ({"profile": p, "app": p} for p in ("performance", "power-saver"))
    assert asked_for([], False) is None
    assert asked_for([fast, slow], False) == ("power-saver", "hold", "power-saver")
    assert asked_for([fast], False)[0] == "performance"
    assert asked_for([fast], True) == ("power-saver", "low", "")
    gnome = {"profile": "power-saver", "app": "org.gnome.SettingsDaemon.Power"}
    assert asked_for([gnome], False)[:2] == ("power-saver", "low")
    assert charge_level([]) is None
    assert charge_level([{"percent": 40}, {"percent": 20}]) == 30
    assert charge_level([{"percent": 90, "energy": 9, "energy_full": 10},
                         {"percent": 10, "energy": 4, "energy_full": 40}]) == 26


def level(root, percent, on_ac=False):
    put(root, f"{BATTERY}/capacity", percent)
    full = int((root / BATTERY / "energy_full").read_text()) if (
        root / BATTERY / "energy_full").exists() else None
    if full:
        put(root, f"{BATTERY}/energy_now", full * percent // 100)
    put(root, f"{BATTERY}/status", "Charging" if on_ac else "Discharging")
    put(root, "sys/class/power_supply/AC/online", int(on_ac))


def test_power_saver_at_a_low_battery(machine):  # noqa: F811
    engine, _clock, root = machine("intel-hwp-laptop")
    engine.update_settings({"battery_profile": "performance"})
    level(root, 21)
    assert engine.tick()["reason"] == "battery"
    level(root, 20)
    now = engine.tick()
    assert (now["profile"], now["reason"]) == ("power-saver", "low")
    # Also in a mode chosen before, but not in one that is chosen now.
    engine.update_settings({"turbo": "off"})
    assert engine.snapshot()["reason"] == "low"
    engine.update_settings({"mode": "performance"})
    assert engine.snapshot()["profile"] == "performance"
    level(root, 12)
    assert engine.tick()["reason"] == "manual"
    level(root, 13, on_ac=True)
    assert engine.tick()["reason"] == "manual"
    level(root, 13)
    assert engine.tick()["reason"] == "low"  # Unplugged again: a new time.
    engine.update_settings({"low_percent": 0})
    assert engine.snapshot()["profile"] == "performance"


def test_words_for_the_reason():
    base = {"profile": "power-saver", "app": "", "asked_by": ""}
    assert "battery is low" in reason({**base, "reason": "low"})
    assert reason({**base, "reason": "hold", "asked_by": "org.x.Game"}).endswith("Game")
    assert reason({**base, "reason": "hold"}).endswith("a program")


def test_the_source_for_apt(tmp_path, monkeypatch, capsys):
    paths = {name: tmp_path / name for name in ("KEY", "TEMPLATE", "ACTIVE")}
    for name, path in paths.items():
        monkeypatch.setattr(source, name, path)
    monkeypatch.setattr(source, "HELPER", str(paths["KEY"]))
    paths["TEMPLATE"].write_text((ROOT / "data/auto-cpufreq-mod.sources").read_text())
    assert not source.offered() and source.main("on") == 2
    paths["KEY"].write_text("key")
    answer = subprocess.CompletedProcess([], 0, "", "")
    monkeypatch.setattr(source, "ask", lambda: answer)
    assert source.offered() and not source.is_on(paths["ACTIVE"])
    assert source.main("on") == 0 and source.is_on(paths["ACTIVE"])
    paths["ACTIVE"].write_text(paths["TEMPLATE"].read_text() + "Enabled: no\n")
    assert not source.is_on(paths["ACTIVE"])
    assert source.main("off") == 0 == source.main("off") and not paths["ACTIVE"].exists()
    answer.returncode, answer.stdout = 100, "E: no network\n"
    assert source.main("on") == 100 and not paths["ACTIVE"].exists()
    assert "no network" in capsys.readouterr().out
    assert source.main() == 2


def test_the_other_service_is_a_conflict():
    assert "power-profiles-daemon" in daemon.CONFLICTS
