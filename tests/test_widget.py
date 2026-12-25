"""The widget has to show the same processor as the window."""
import json
import shutil
import subprocess
from pathlib import Path

import gi
import pytest

gi.require_version("Gtk", "4.0")
gi.require_version("Gsk", "4.0")
gi.require_version("Adw", "1")
from acfm.core.engine import Engine  # noqa: E402
from acfm.core.settings import SettingsStore  # noqa: E402
from acfm.ui.scenes import core_layout, core_load  # noqa: E402
from machines import MACHINES, FakeMsr, KernelSysfs, build, put  # noqa: E402
from test_engine import Clock  # noqa: E402

CORES = Path(__file__).parent.parent / "extension/cores.js"
SCRIPT = """
import {coresOf, layoutOf, speedShare} from 'file://%s';
const {sample, facts} = JSON.parse(ARGV[0]);
const cores = coresOf(sample, facts);
print(JSON.stringify([cores, layoutOf(cores, facts.kinds, 100), speedShare(1.2e6, facts)]));
"""
needs_gjs = pytest.mark.skipif(not shutil.which("gjs"), reason="gjs is not installed")


def widget(tmp_path, sample, facts):
    script = tmp_path / "widget.js"
    script.write_text(SCRIPT % CORES)
    out = subprocess.run(["gjs", "-m", script, json.dumps({"sample": sample, "facts": facts})],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def pairs(count, kinds=None):
    return {"min_khz": 400_000, "max_khz": 3_400_000, "kinds": kinds or {},
            "chip": {"core_cpus": count}}


@needs_gjs
def test_the_laptop_with_two_cores_and_four_threads(tmp_path):
    loads = {"0": 3, "1": 24, "2": 5, "3": 8}
    cores, places, speed = widget(
        tmp_path, {"core_load": loads, "core_khz": {"0": 1.2e6}},
        pairs([[0, 2], [1, 3]]))
    assert [c["load"] for c in cores] == [4, 16] and len(places) == 2
    assert sum(c["load"] for c in cores) / 2 == sum(loads.values()) / 4
    assert cores[1]["threads"] == [24, 8] and speed == pytest.approx(0.8 / 3)


@needs_gjs
@pytest.mark.parametrize("groups, small", [
    ([[0, 2], [1, 3]], 0), ([[0], [1], [2], [3]], 0),
    ([[2 * i, 2 * i + 1] for i in range(6)], 0), ([[i] for i in range(16)], 0),
    ([[2 * i, 2 * i + 1] for i in range(8)] + [[i] for i in range(16, 32)], 16),
    ([[i] for i in range(10)], 8), ([[i] for i in range(7)], 0)])
def test_the_same_places_as_in_the_window(tmp_path, groups, small):
    first = [str(g[0]) for g in groups]
    kinds = {c: "efficiency" if small and i >= len(first) - small else "performance"
             for i, c in enumerate(first)}
    loads = {str(c): 7 * c % 100 for g in groups for c in g}
    cores, places, _speed = widget(tmp_path, {"core_load": loads}, pairs(groups, kinds))
    window = core_layout(first, kinds, 100, 100)
    assert [c["first"] for c in cores] == first
    for core, place in zip(cores, places):
        assert place == pytest.approx(window[core["first"]])
        cpus = next(g for g in groups if str(g[0]) == core["first"])
        assert core["load"] == pytest.approx(core_load(loads, cpus))


def test_the_power_limit_follows_the_laptop(tmp_path):
    build(tmp_path, **MACHINES["intel-hwp-laptop"])
    fs = KernelSysfs(tmp_path)
    engine = Engine(SettingsStore(tmp_path / "s.json"), fs, Clock(), FakeMsr(fs))
    zone = "sys/class/powercap/intel-rapl:0"
    put(tmp_path, f"{zone}/constraint_0_power_limit_uw", 17_000_000)
    assert engine.snapshot()["power"]["power_limit"] == 17
    put(tmp_path, f"{zone}/constraint_0_power_limit_uw", 12_000_000)
    assert engine.snapshot()["power"] == {"power_limit": 12, "power_scale": 12}


@needs_gjs
def test_the_battery_of_the_widget(tmp_path):
    script = tmp_path / "battery.js"
    script.write_text(f"""
import {{batteryOf}} from 'file://{CORES}';
const one = {{status: 'Discharging', energy: 20, energy_full: 40, calm: 8, percent: 50}};
print(JSON.stringify([batteryOf([]), batteryOf([one]),
    batteryOf([one, {{...one, status: 'Not charging', energy: 40, calm: 0, percent: 100}}]),
    batteryOf([{{...one, status: 'Charging', to_full: 3600}}]),
    batteryOf([{{status: 'Full', percent: 99}}])]));""")
    none, half, two, filling, full = json.loads(subprocess.run(
        ["gjs", "-m", script], capture_output=True, text=True, check=True).stdout)
    assert none is None
    assert half == {"percent": 50, "watts": 8, "charging": False, "seconds": 9000}
    assert two["percent"] == 75 and two["seconds"] == 27000
    assert filling["charging"] and filling["seconds"] == 3600
    assert full == {"percent": 99, "watts": 0, "charging": False, "seconds": None}
