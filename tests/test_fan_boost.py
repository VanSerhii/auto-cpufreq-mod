"""The fan of a Dell at full speed, and that it is always given back."""
import pytest

from acfm.core.engine import Engine
from acfm.core.settings import InvalidSetting, SettingsStore
from acfm.hw.board import Board
from machines import MACHINES, FakeMsr, KernelSysfs, build, put
from test_engine import Clock

CHIP = "sys/class/hwmon/hwmon4"


class DellSysfs(KernelSysfs):
    """As measured on an OptiPlex 3050: at a fixed speed the state is an error."""
    writes, broken = (), False

    def read(self, path, default=None):
        value = super().read(path, default)
        return default if path.endswith("pwm1_enable") and value != "2" else value

    def write(self, path, value):
        if "pwm" in path:
            if self.broken:
                raise OSError(5, "Input/output error")
            self.writes = (*self.writes, value)
        super().write(path, value)


def start(root, state=2, **changes):
    if not (root / "proc").exists():
        build(root, **{**MACHINES["intel-desktop"], "fan": 1990})
        if state:
            put(root, f"{CHIP}/pwm1_enable", state)
    fs, clock = DellSysfs(root), Clock()
    store = SettingsStore(root / "settings.json")
    store.update(changes)
    return Engine(store, fs, clock, FakeMsr(fs), Board(fs, lambda _n: None)), fs, clock


def state(root):
    return (root / CHIP / "pwm1_enable").read_text().strip()


def test_full_speed_and_back(tmp_path):
    engine, fs, _clock = start(tmp_path)
    engine.tick()
    assert engine.capabilities()["fan_full"] and fs.writes == ()  # Nothing unasked
    engine.update_settings({"fan_full": True})
    assert state(tmp_path) == "1"
    engine.tick()
    assert fs.writes == (1,)
    engine.update_settings({"fan_full": False})
    engine.tick()
    assert state(tmp_path) == "2" and fs.writes == (1, 2)


def test_given_back_when_the_service_ends(tmp_path):
    engine, _fs, _clock = start(tmp_path)
    engine.update_settings({"fan_full": True})
    engine.close()
    assert state(tmp_path) == "2"
    start(tmp_path)[0].tick()
    assert state(tmp_path) == "1"  # The wish of the user stays.


def test_after_a_kill_it_can_still_be_given_back(tmp_path):
    engine, _fs, _clock = start(tmp_path)
    engine.update_settings({"fan_full": True})
    engine, _fs, _clock = start(tmp_path)
    engine.tick()
    assert engine.capabilities()["fan_full"]
    engine.update_settings({"fan_full": False})
    assert state(tmp_path) == "2"


def test_again_after_a_sleep(tmp_path):
    engine, fs, clock = start(tmp_path)
    engine.update_settings({"fan_full": True})
    put(tmp_path, f"{CHIP}/pwm1_enable", 2)
    clock.now += 2
    engine.tick()
    assert state(tmp_path) == "2"  # Not asked all the time.
    clock.now += 5
    engine.tick()
    assert state(tmp_path) == "1"


def test_giving_back_is_tried_until_it_works(tmp_path):
    engine, fs, _clock = start(tmp_path)
    engine.update_settings({"fan_full": True})
    fs.broken = True
    engine.update_settings({"fan_full": False})
    assert any("pwm1_enable" in p for p in engine.problems)
    fs.broken = False
    engine.tick()
    assert state(tmp_path) == "2"


@pytest.mark.parametrize("found", [None, 1])  # No switch, or one that tells nothing
def test_not_offered_where_it_is_not_known(tmp_path, found):
    engine, fs, _clock = start(tmp_path, found)
    assert not engine.capabilities()["fan_full"]
    with pytest.raises(InvalidSetting):
        engine.update_settings({"fan_full": True})
    engine.close()
    assert fs.writes == ()


def test_other_chips_are_left_alone(tmp_path):
    build(tmp_path, **{**MACHINES["intel-desktop"], "fan": None})
    put(tmp_path, "sys/class/hwmon/hwmon5/name", "nct6798")
    put(tmp_path, "sys/class/hwmon/hwmon5/pwm1_enable", 2)
    assert not start(tmp_path)[0].capabilities()["fan_full"]
