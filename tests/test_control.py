"""The charge limit, the watcher for turbo and the comparison."""
import json
import subprocess
import sys

import pytest

from acfm import burn
from acfm.core.compare import Result, average, better
from acfm.core.watcher import TurboWatcher
from acfm.daemon import main
from machines import put
from test_expert import machine, start  # noqa: F401

BAT = "sys/class/power_supply/BAT0"
END, START = f"{BAT}/charge_control_end_threshold", f"{BAT}/charge_control_start_threshold"
IDEAPAD = "sys/bus/platform/drivers/ideapad_acpi/VPC2004:00/conservation_mode"
LAPTOP = dict(name="intel-hwp-laptop", battery="Charging", ac=1)


def text(root, path):
    return (root / path).read_text().strip()


def test_percent_limit_moves_both_ways(machine):  # noqa: F811
    engine, _clock, root = machine(**LAPTOP, charge="percent")
    assert engine.capabilities()["charge"] == "percent"
    for limit, start_at in ((80, "75"), (60, "55"), (90, "85")):
        assert engine.update_settings({"charge_limit": limit})["problems"] == []
        assert (text(root, END), text(root, START)) == (str(limit), start_at)
    assert engine.update_settings({"charge_limit": 0})["problems"] == []
    assert (text(root, END), text(root, START)) == ("100", "0")


def test_limit_of_somebody_else_is_left_alone(machine):  # noqa: F811
    engine, _clock, root = machine(**LAPTOP, charge="percent")
    put(root, END, 85)
    engine.tick()
    assert text(root, END) == "85"


def test_limit_stays_when_the_service_stops(machine):  # noqa: F811
    engine, _clock, root = machine(**LAPTOP, charge="percent")
    engine.update_settings({"charge_limit": 80})
    engine.close()
    assert text(root, END) == "80"
    start(root).update_settings({"charge_limit": 0})


def test_dell_needs_its_own_mode(machine):  # noqa: F811
    engine, _clock, root = machine(**LAPTOP, charge="percent dell")
    engine.update_settings({"charge_limit": 80})
    assert "[Custom]" in text(root, f"{BAT}/charge_types") and text(root, END) == "80"
    engine.update_settings({"charge_limit": 0})
    assert "[Standard]" in text(root, f"{BAT}/charge_types")


@pytest.mark.parametrize("charge, path, on, off", [
    ("types", f"{BAT}/charge_types", "Fast [Long_Life]", "[Fast] Long_Life"),
    ("ideapad", IDEAPAD, "1", "0")])
def test_fixed_limit(machine, charge, path, on, off):  # noqa: F811
    engine, _clock, root = machine(**LAPTOP, charge=charge)
    assert engine.capabilities()["charge"] == "fixed"
    assert engine.update_settings({"charge_limit": 80})["problems"] == []
    assert text(root, path) == on
    engine.update_settings({"charge_limit": 0})
    assert text(root, path) == off


def test_no_limit_offered(machine):  # noqa: F811
    assert machine(**LAPTOP)[0].capabilities()["charge"] == ""


def test_charge_fully_once(machine):  # noqa: F811
    engine, _clock, root = machine(**LAPTOP, charge="percent")
    engine.update_settings({"charge_limit": 80})
    engine.update_settings({"charge_once": True})
    assert text(root, END) == "100"
    put(root, f"{BAT}/capacity", 100)
    engine.tick()
    assert text(root, END) == "80" and engine.store.values["charge_once"] is False
    put(root, f"{BAT}/capacity", 70)
    engine.update_settings({"charge_once": True})
    put(root, "sys/class/power_supply/AC/online", 0)
    engine.tick()
    assert text(root, END) == "80"


def test_removal_takes_the_limit_back(machine):  # noqa: F811
    engine, _clock, root = machine(**LAPTOP, charge="percent")
    engine.update_settings({"charge_limit": 80})
    assert main(["--charge-fully", "--test-root", str(root)]) == 0
    assert text(root, END) == "100"


def test_watcher():
    watcher = TurboWatcher()
    see = lambda load, now, heat=50, core=0: watcher.update(load, [core], heat, 73, now)
    assert not see(5, 0)
    assert see(30, 2)                         # Work: at once.
    assert see(5, 4) and see(5, 8)            # A short pause changes nothing.
    assert not see(5, 12) and watcher.why == "idle"
    assert see(8, 14, core=95)                # One busy core is enough.
    assert not see(90, 16, heat=66) and watcher.why == "warm"
    assert not see(90, 18, heat=61)           # It has to cool down first.
    assert see(90, 20, heat=58)
    assert see(90, 22, heat=None)


def turbo(engine):
    return engine.snapshot()["cpu"]["turbo"]


def test_method_decides_about_turbo(machine):  # noqa: F811
    engine, clock, root = machine("intel-desktop")
    engine.tick()
    assert turbo(engine) is True and engine.snapshot()["watcher"] == ""
    snapshot = engine.update_settings({"method": "watch"})
    assert turbo(engine) is False and snapshot["watcher"] == "idle"
    put(root, "proc/stat", "cpu 900 0 100 1100 0 0 0 0\ncpu0 900 0 0 300 0 0 0 0")
    clock.now += 2
    assert engine.tick()["watcher"] == "load" and turbo(engine) is True
    assert engine.history[-1]["turbo"] is True
    clock.now += 2
    engine.tick()
    clock.now += 7
    engine.tick()
    assert turbo(engine) is False
    engine.update_settings({"turbo": "on"})   # The user's own choice is stronger.
    assert turbo(engine) is True
    engine.update_settings({"turbo": "auto", "mode": "performance"})
    assert turbo(engine) is True


def test_comparison():
    assert better([100, 101], [102, 99]) == 0
    assert better([100, 104], [120, 125]) == -1 and better([120, 125], [100, 104]) == 1
    assert better([100, 104], [120, 125], less_is_better=False) == 1
    assert better([100, 140], [130, 150]) == 0  # Only one of the runs shows it.
    assert better([100, 100], [102, 102]) == 0  # Too small to matter.
    assert better([None, 5], [9, 9]) == 0
    both = average([Result(10, 20, 24), Result(20, 40, 36)])
    assert (both.answer_ms, both.joules, both.degrees) == (15, 1.0, None)


def test_bench_reports():
    code = f"import subprocess, sys, os; sys.exit(subprocess.call([sys.executable, " \
           f"{burn.__file__!r}, '2', str(os.getpid()), 'bench']))"
    out = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True,
                         check=True, timeout=20).stdout
    values = json.loads(out)
    assert values["ms"] > 0 and values["work"] > 0
