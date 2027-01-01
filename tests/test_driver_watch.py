"""A driver that freezes the computer is left out after the restart."""
import json

import pytest

from acfm.core.driver_watch import GOOD_AFTER
from acfm.core.engine import Engine
from acfm.core.settings import SettingsStore
from acfm.hw.board import DELL, Board
from machines import MACHINES, FakeMsr, KernelSysfs, board_chip, build, put
from test_engine import Clock


class Freeze(BaseException):
    """The computer stands still: nothing after this line runs any more."""


class Computer:
    def __init__(self, root):
        self.root, self.tried, self.gone, self.bad, self.boots = root, [], [], {}, 0
        build(root, **{**MACHINES["intel-desktop"], "fan": None})
        put(root, "sys/block/sda/device/vendor", "ATA")
        self.kernel("7.0.0-14")

    def kernel(self, release):
        put(self.root, "proc/sys/kernel/osrelease", release)

    def _load(self, name):
        self.tried.append(name)
        # What is on the disk at this moment is all that stays after a freeze.
        what = self.bad.get(name)
        if what == "freeze":
            raise Freeze
        if what == "hang":
            return False
        if what == "crash":
            put(self.root, "proc/sys/kernel/tainted", 128)
        if name == "it87" and not what:
            board_chip(self.root)
        return True

    def _unload(self, name):
        self.gone.append(name)
        for file in self.root.glob("sys/class/hwmon/hwmon20/*"):
            file.unlink()

    def start(self, reboot=True):
        if reboot:
            self.boots += 1
            put(self.root, "proc/sys/kernel/random/boot_id", f"boot-{self.boots}")
            put(self.root, "proc/sys/kernel/tainted", 0)
        self.tried, fs, self.clock = [], KernelSysfs(self.root), Clock()
        return Engine(SettingsStore(self.root / "settings.json"), fs, self.clock,
                      FakeMsr(fs), Board(fs, self._load, self._unload))


@pytest.fixture
def computer(tmp_path):
    return Computer(tmp_path)


def test_a_freeze_in_the_search(computer):
    computer.bad = {"it87": "freeze"}
    with pytest.raises(Freeze):
        computer.start().find_board_sensors()
    engine = computer.start()
    assert engine.store.values["blocked_drivers"] == ["it87"]
    assert computer.tried == []  # Nothing is loaded by itself.
    engine.find_board_sensors()
    assert "it87" not in computer.tried and "drivetemp" in computer.tried
    engine.close()
    assert computer.start().store.values["blocked_drivers"] == ["it87"]


def test_what_was_found_before_the_freeze_stays(computer):
    computer.bad = {"drivetemp": "freeze"}
    with pytest.raises(Freeze):
        computer.start().find_board_sensors()
    values = computer.start().store.values
    assert values["board_drivers"] == ["it87"]
    assert values["blocked_drivers"] == ["drivetemp"]
    assert computer.tried == ["it87"]


def test_a_freeze_soon_after(computer):
    engine = computer.start()
    assert engine.find_board_sensors()
    engine.tick()  # And here the plug is pulled, or the computer freezes.
    values = computer.start().store.values
    assert values["board_drivers"] == [] and values["blocked_drivers"] == ["it87"]
    assert computer.tried == []


def test_a_driver_proves_itself_once_for_each_kernel(computer):
    engine = computer.start()
    engine.find_board_sensors()
    computer.clock.now += GOOD_AFTER + 1
    engine.tick()
    assert computer.start().store.values["board_drivers"] == ["it87"]
    assert computer.start().store.values["board_drivers"] == ["it87"]  # No end seen
    computer.kernel("7.0.0-15")
    computer.start()
    assert computer.start().store.values["blocked_drivers"] == ["it87"]


def test_a_normal_end_is_no_crash(computer):
    engine = computer.start()
    engine.find_board_sensors()
    engine.close()
    assert computer.start().store.values["board_drivers"] == ["it87"]


def test_a_restart_of_the_service_alone_is_no_crash(computer):
    computer.start().find_board_sensors()
    engine = computer.start(reboot=False)
    assert engine.store.values["board_drivers"] == ["it87"]


@pytest.mark.parametrize("harm", ["hang", "crash"])
def test_a_driver_that_reports_an_error(computer, harm):
    computer.bad = {"it87": harm}
    engine = computer.start()
    assert not engine.find_board_sensors()
    assert engine.search["failed"] == ["it87"] and computer.gone == ["it87"]
    assert engine.store.values["blocked_drivers"] == ["it87"]
    assert computer.tried[-1] == "drivetemp"  # The others are tried all the same.


def test_undo_takes_the_driver_away_at_once(computer):
    engine = computer.start()
    engine.find_board_sensors()
    assert engine.capabilities()["has_fan"]
    # The chips after the right one are not even tried.
    assert engine.search["tried"] == ["nct6775", "it87", "drivetemp"]
    engine.update_settings({"board_drivers": []})
    assert computer.gone == ["it87"] and not engine.capabilities()["has_fan"]
    engine.update_settings({"blocked_drivers": []})
    computer.start()
    assert computer.tried == []


def test_allowed_again(computer):
    computer.bad = {"it87": "freeze"}
    with pytest.raises(Freeze):
        computer.start().find_board_sensors()
    engine, computer.bad = computer.start(), {}
    engine.update_settings({"blocked_drivers": []})
    assert engine.find_board_sensors()


def test_a_guilty_dell_driver_switches_full_speed_off(computer):
    store = SettingsStore(computer.root / "settings.json")
    store.update({"board_drivers": [DELL], "fan_full": True})
    computer.start()
    values = computer.start().store.values
    assert values["blocked_drivers"] == [DELL] and not values["fan_full"]


def test_nothing_is_tried_when_it_cannot_be_written_down(computer):
    engine = computer.start()
    engine.watch.path = computer.root / "no" / "such" / "folder"
    assert not engine.find_board_sensors() and computer.tried == []


@pytest.mark.parametrize("text", ["", "{", "[]", '{"trying": 1}', "null"])
def test_a_broken_file(computer, text):
    (computer.root / "drivers.json").write_text(text)
    assert computer.start().store.values["blocked_drivers"] == []


def test_the_name_is_on_the_disk_before_the_driver_starts(computer):
    engine, seen = computer.start(), []
    load = engine.board._load
    engine.board._load = lambda name: (seen.append(json.loads(
        (computer.root / "drivers.json").read_text())["trying"] == [name]), load(name))[1]
    engine.find_board_sensors()
    assert seen and all(seen)
