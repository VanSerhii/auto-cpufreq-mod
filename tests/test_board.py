"""The search for the sensors of a desktop board."""
import pytest

from acfm.core.engine import Engine
from acfm.core.settings import InvalidSetting, SettingsStore, validate
from acfm.hw.board import DRIVERS, Board, computer, load
from machines import MACHINES, FakeMsr, KernelSysfs, board_chip, build, nuvoton, put
from test_engine import Clock

DESKTOP = {**MACHINES["intel-desktop"], "fan": None}


def start(root, right="it87"):
    tried = []

    def driver(name):
        tried.append(name)
        if name == right:
            board_chip(root)

    fs = KernelSysfs(root)
    engine = Engine(SettingsStore(root / "settings.json"), fs, Clock(), FakeMsr(fs),
                    Board(fs, driver))
    return engine, tried


def test_the_fans_appear_and_come_back_after_a_restart(tmp_path):
    build(tmp_path, **DESKTOP)
    put(tmp_path, "sys/class/dmi/id/board_vendor", "Gigabyte Technology Co., Ltd.")
    engine, tried = start(tmp_path)
    facts = engine.capabilities()
    assert facts["board_search"] and not facts["has_fan"] and tried == []
    assert engine.find_board_sensors()
    assert tried == ["it87"]  # The likely one first, and no other after it.
    facts = engine.capabilities()
    assert facts["has_fan"] and not facts["board_search"]
    assert engine.snapshot()["sample"]["fan"] == 981  # Of the processor, not the fastest
    _again, tried = start(tmp_path)
    assert tried == ["it87"]


def test_nothing_is_kept_when_nothing_is_found(tmp_path):
    build(tmp_path, **DESKTOP)
    engine, tried = start(tmp_path, right="")
    assert not engine.find_board_sensors()
    assert sorted(tried) == sorted(DRIVERS)
    assert engine.store.values["board_drivers"] == []


def test_not_offered_to_laptops_and_virtual_machines(tmp_path):
    build(tmp_path / "a", **{**MACHINES["intel-hwp-laptop"], "fan": None})
    assert not start(tmp_path / "a")[0].capabilities()["board_search"]
    build(tmp_path / "b", **{**DESKTOP, "flags": "avx hypervisor"})
    assert not start(tmp_path / "b")[0].capabilities()["board_search"]


def test_only_known_drivers():
    for names in (["evil"], ["it87 ignore_resource_conflict=1"], "it87", [1]):
        with pytest.raises(InvalidSetting):
            validate({"board_drivers": names})
    with pytest.raises(ValueError):
        load("evil")


@pytest.mark.parametrize("names, expected", [
    ({"sys_vendor": "HP", "product_name": "HP Laptop 15"}, "HP Laptop 15"),
    ({"sys_vendor": "Dell Inc.", "product_name": "OptiPlex 3050"}, "Dell Inc. OptiPlex 3050"),
    ({"sys_vendor": "Gigabyte Technology Co., Ltd.",
      "product_name": "To be filled by O.E.M.", "board_vendor":
      "Gigabyte Technology Co., Ltd.", "board_name": "H77M-D3H"},
     "Gigabyte Technology Co., Ltd. H77M-D3H"),
    ({"sys_vendor": "ASUS", "product_name": "System Product Name"}, "ASUS"), ({}, "")])
def test_name_of_the_computer(names, expected):
    assert computer(lambda p: names.get(p.rsplit("/", 1)[1], "")) == expected


def inputs(root):
    fs = KernelSysfs(root)
    found = Engine(SettingsStore(root / "s.json"), fs, Clock(), FakeMsr(fs),
                   Board(fs, lambda _n: None)).details.read()["sensors"]
    return [s for s in found if s["chip"] == "it8728"]


def test_voltages_of_a_real_h77m(tmp_path):
    build(tmp_path, **DESKTOP)
    board_chip(tmp_path)
    found = {s["meaning"]: s["value"] for s in inputs(tmp_path) if s["meaning"]}
    assert found["12v"] == pytest.approx(12.18)
    assert found["5v"] == pytest.approx(5.0)
    assert found["3v3"] == pytest.approx(3.22, abs=0.01)
    assert (found["vcore"], found["dram"], found["vtt"]) == (0.89, 1.52, 1.07)
    assert "vaxg" not in found  # 2.22 V cannot be true.
    assert found["cpu_fan"] == 981 and found["case_fan:2"] == 1285
    assert [s["value"] for s in inputs(tmp_path) if s["main"]] == [981]


def test_no_names_where_they_could_be_wrong(tmp_path):
    build(tmp_path, **DESKTOP)
    board_chip(tmp_path, "Z170X-Gaming 3")  # Unknown board.
    assert not any(s["meaning"] for s in inputs(tmp_path))
    board_chip(tmp_path)
    put(tmp_path, "sys/class/hwmon/hwmon20/in2_input", 1500)  # 9 V instead of 12 V.
    assert not any(s["meaning"] for s in inputs(tmp_path))
    assert [s["value"] for s in inputs(tmp_path)][:2] == [981, 0]


def test_the_table_of_boards_is_sound():
    from acfm.hw.boards import BOARDS, LAYOUTS
    from acfm.hw.wiring import KINDS
    from acfm.ui.labels import sensor_meaning
    assert len({n for names in BOARDS.values() for n in names}) > 250
    for (_maker, kind), names in BOARDS.items():
        assert kind in KINDS
        for name, index in names.items():
            assert name == name.lower() and 0 <= index < len(LAYOUTS)
    for inputs in LAYOUTS:
        for stem, (meaning, factor) in inputs.items():
            assert sensor_meaning(meaning), meaning
            assert factor > 0 and (factor == 1 or stem.startswith("in"))


def named(root):
    fs = KernelSysfs(root)
    found = Engine(SettingsStore(root / "s.json"), fs, Clock(), FakeMsr(fs),
                   Board(fs, lambda _n: None)).details.read()["sensors"]
    return {s["meaning"]: s["value"] for s in found if s["meaning"]}


ASUS = ("ASUSTeK COMPUTER INC.", "ROG STRIX B550-F GAMING (WI-FI)")
# As Linux shows it: the kernel has doubled in2, in3, in7 and in8 already.
VOLTS = (600, 1000, 3376, 3344, 1000, 900, 700, 3376, 3200, 1800, 0, 0, 0, 0, 0)


def test_an_asus_board_with_a_nuvoton_chip(tmp_path):
    build(tmp_path, **DESKTOP)
    nuvoton(tmp_path, *ASUS, volts=VOLTS, fans=(700, 1100))
    found = named(tmp_path)
    assert found["12v"] == pytest.approx(12.0) and found["5v"] == pytest.approx(5.0)
    assert found["3v3"] == pytest.approx(3.344) and found["vcore"] == pytest.approx(1.2)
    assert found["vbat"] == pytest.approx(3.2)
    assert "vtt" not in found  # Kernels differ in the scale of in9.


def test_fans_of_an_asrock_board(tmp_path):
    build(tmp_path, **DESKTOP)
    volts = (600, 0, 3376, 3344, 1820, 0, 0, 3376, 3200, 0, 0, 1050, 1670, 0, 1800)
    nuvoton(tmp_path, "ASRock", "B450M Pro4", "nct6779", volts, (700, 1100, 0, 0, 0))
    found = named(tmp_path)
    assert found["cpu_fan"] == 1100 and found["case_fan:1"] == 700
    assert found["12v"] == pytest.approx(12.0, abs=0.05)


@pytest.mark.parametrize("vendor, board, chip, volts", [
    (*ASUS, "it8728", VOLTS), ("ASRock", ASUS[1], "nct6798", VOLTS),
    (ASUS[0], "ROG STRIX B550-F GAMING II", "nct6798", VOLTS),
    (*ASUS, "nct6798", (*VOLTS[:4], 1400, *VOLTS[5:]))])  # 16.8 V
def test_no_names_unless_everything_fits(tmp_path, vendor, board, chip, volts):
    build(tmp_path, **DESKTOP)
    nuvoton(tmp_path, vendor, board, chip, volts, (700, 1100))
    assert named(tmp_path) == {}


def test_the_report_has_the_raw_numbers(tmp_path):
    from acfm.core.report import board_inputs
    build(tmp_path, **DESKTOP)
    board_chip(tmp_path, "Z170X-Gaming 3")
    first, second = board_inputs(KernelSysfs(tmp_path))
    assert "it8728" in first and "Z170X-Gaming 3" in first and "unknown" in first
    assert "in2=2030" in second and "in7=3380 (3VSB)" in second and "fan1=981" in second
    board_chip(tmp_path)
    assert board_inputs(KernelSysfs(tmp_path))[0].endswith("names known")
