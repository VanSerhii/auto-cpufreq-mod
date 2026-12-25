"""The fan of an HP laptop, read from its controller."""
import pytest

from acfm.core.engine import Engine
from acfm.core.settings import SettingsStore
from acfm.hw.board import Board
from acfm.hw.ec_fan import HP, IO, EcFan
from machines import MACHINES, FakeMsr, KernelSysfs, build, put
from test_engine import Clock


def controller(root, values, size=256):
    memory = bytearray(size)
    for place, value in values.items():
        memory[place] = value
    path = root / IO.lstrip("/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(memory))


def laptop(root, board="85F3", vendor="HP"):
    build(root, **{**MACHINES["intel-hwp-laptop"], "fan": None})
    put(root, "sys/class/dmi/id/board_vendor", vendor)
    put(root, "sys/class/dmi/id/board_name", board)


def engine(root, load=lambda _n: None):
    fs, clock = KernelSysfs(root), Clock()
    return Engine(SettingsStore(root / "s.json"), fs, clock, FakeMsr(fs), Board(fs, load)), clock


def test_the_laptop_shows_its_fan(tmp_path):
    laptop(tmp_path)
    loaded = []

    def load(name):
        loaded.append(name)
        controller(tmp_path, {0x11: 27, 0x12: 50})

    machine, clock = engine(tmp_path, load)
    assert loaded == ["ec_sys"]
    facts = machine.capabilities()
    assert facts["has_fan"] and not facts["board_search"]
    assert machine.snapshot()["sample"]["fan"] == 2700
    fans = [s for s in machine.details.read()["sensors"] if s["kind"] == "fan"]
    assert [(f["value"], f["meaning"], f["main"]) for f in fans] == [(2700, "cpu_fan", True)]
    controller(tmp_path, {})
    clock.now += 10
    assert machine.tick()["sample"]["fan"] == 0  # At rest, still a fan.


def test_zeros_of_a_driver_do_not_hide_it(tmp_path):
    laptop(tmp_path)
    put(tmp_path, "sys/class/hwmon/hwmon9/name", "hp")
    put(tmp_path, "sys/class/hwmon/hwmon9/fan1_input", 0)
    put(tmp_path, "sys/class/hwmon/hwmon9/fan2_input", 0)
    controller(tmp_path, {0x11: 31})
    machine, _clock = engine(tmp_path)
    assert machine.snapshot()["sample"]["fan"] == 3100
    assert [s["value"] for s in machine.details.read()["sensors"] if s["kind"] == "fan"] == [3100]


@pytest.mark.parametrize("board, vendor", [("85F4", "HP"), ("85F3", "Other"), ("", "")])
def test_an_unknown_laptop_is_left_alone(tmp_path, board, vendor):
    laptop(tmp_path, board, vendor)
    controller(tmp_path, {0x11: 27})
    loaded = []
    machine, _clock = engine(tmp_path, loaded.append)
    assert not loaded and not machine.capabilities()["has_fan"]


def test_without_an_answer_there_is_no_fan(tmp_path):
    laptop(tmp_path)
    assert not engine(tmp_path)[0].capabilities()["has_fan"]
    controller(tmp_path, {0x11: 0xFF})
    assert not engine(tmp_path)[0].capabilities()["has_fan"]


def test_the_time_of_a_turn(tmp_path):
    laptop(tmp_path, "87FE")
    controller(tmp_path, {0xB2: 160 & 0xFF, 0xB3: 0})
    assert EcFan(KernelSysfs(tmp_path)).read() == [3000]
    controller(tmp_path, {0xB2: 1})  # 480 000 turns: nonsense.
    assert not EcFan(KernelSysfs(tmp_path)).read()
    assert all(board == board.upper() for board in HP)


def test_the_controller_is_only_read():
    import inspect
    from acfm.hw import ec_fan
    assert "write" not in inspect.getsource(ec_fan.EcFan)
