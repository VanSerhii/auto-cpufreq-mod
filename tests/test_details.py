"""Which processor it is, and all that its sensors tell."""
import pytest

from acfm.hw.identity import identify, suffix
from machines import put
from test_expert import machine  # noqa: F401


@pytest.mark.parametrize("vendor, family, model, stepping, name, expected", [
    ("Intel", "6", 0x9E, 9, "Intel Core i5-7500T", ("Kaby Lake", "desktop", "", 2017)),
    ("Intel", "6", 0x9E, 10, "Intel Core i7-8700K", ("Coffee Lake", "desktop", "", 2017)),
    ("Intel", "6", 0x9E, 13, "Intel Core i7-9750H", ("Coffee Lake Refresh", "mobile", "", 2018)),
    ("Intel", "6", 0x7E, 5, "Intel Core i3-1005G1", ("Ice Lake-U", "mobile", "pch", 2019)),
    ("Intel", "6", 0x8E, 12, "Intel Core i5-10210U", ("Comet Lake-U", "mobile", "pch", 2019)),
    ("Intel", "6", 0x8E, 12, "Intel Core i5-8265U", ("Whiskey Lake", "mobile", "pch", 2018)),
    ("Intel", "6", 0xB7, 1, "Intel Core i9-13900HX", ("Raptor Lake", "mobile", "", 2022)),
    ("Intel", "6", 0x55, 4, "Intel Xeon Gold 6130", ("Skylake-X / Cascade Lake", "server", "", 2017)),
    ("Intel", "6", 0x17, 10, "Intel Core 2 Duo T9400", ("Penryn / Wolfdale", "mobile", "", 2008)),
    ("AMD", "25", 0x21, 0, "AMD Ryzen 7 5800X", ("Vermeer", "desktop", "chiplets", 2020)),
    ("AMD", "25", 0x50, 0, "AMD Ryzen 5 5600G", ("Cezanne / Barceló", "desktop", "", 2021)),
    ("AMD", "25", 0x50, 0, "AMD Ryzen 7 5800H", ("Cezanne / Barceló", "mobile", "", 2021)),
    ("AMD", "26", 0x24, 0, "AMD Ryzen AI 9 HX 370", ("Strix Point", "mobile", "", 2024)),
    ("AMD", "21", 0x13, 1, "AMD A10-6800K APU", ("Richland", "desktop", "", 2013)),
    ("AMD", "23", 0x31, 0, "AMD EPYC 7702", ("Rome / Castle Peak", "server", "chiplets", 2019)),
    ("Intel", "18", 1, 0, "Intel Core Next 999", ("", "desktop", "", 0)),
    ("", "", 0, 0, "QEMU Virtual CPU", ("", "desktop", "", 0))])
def test_who_it_is(vendor, family, model, stepping, name, expected):
    found = identify(vendor, family, model, stepping, name)
    assert (found["codename"], found["kind"], found["layout"], found["year"]) == expected


def test_letters_after_the_number():
    assert [suffix(n) for n in ("Intel Core i5-7500T", "Intel Core i3-1005G1",
                                "AMD Ryzen 7 5800X3D", "Intel Core i5-7500",
                                "Intel Core Ultra 7 155H")] == ["T", "G1", "X3D", "", "H"]


LAPTOP = dict(name="intel-hwp-laptop", threads=4, l3=4096, extra=True, volts=0.784,
              domains={"core": 1, "uncore": 1}, limits=(17, 200), made_for=15,
              model="Intel(R) Core(TM) i3-1005G1 CPU @ 1.20GHz", number=126)


def test_everything_about_a_laptop(machine):  # noqa: F811
    engine, clock, root = machine(**LAPTOP)
    chip = engine.capabilities()["chip"]
    assert chip["core_cpus"] == [[0, 1], [2, 3]] and chip["codename"] == "Ice Lake-U"
    assert chip["caches"] == {"L1d": (2, 96), "L1i": (2, 64), "L2": (2, 1024), "L3": (1, 4096)}
    assert chip["features"] == ["SSE4.2", "AVX", "AVX2", "AES", "VT-x"]
    assert chip["computer"] == "HP Laptop 15-dw2xxx" and chip["holes"] == []
    first = engine.details.read()
    assert first["volts"] == {"0": 0.784, "2": 0.784} and first["domains"] == {}
    assert first["limits"] == {"long_term": 17}  # 200 W is no limit.
    assert first["graphics_mhz"] == 300 and first["throttled"] == 3
    assert {s["chip"] for s in first["sensors"]} >= {"coretemp", "nvme", "BAT1"}

    put(root, "sys/class/powercap/intel-rapl:0:0/energy_uj", 9000000)
    for cpu in range(4):
        put(root, f"sys/devices/system/cpu/cpu{cpu}/cpuidle/state3/time", 1500000)
    clock.now += 0.4
    assert engine.details.read() is first  # Nobody can look faster than this.
    clock.now += 1.6
    second = engine.details.read()
    assert second["domains"]["core"] == pytest.approx(4)
    assert dict(second["idle"])["C10"] == pytest.approx(75)


def test_voltage_only_where_the_meaning_is_known(machine):  # noqa: F811
    zen3 = dict(name="amd-zen3-passive", number=0x21, volts=1.2)
    assert machine(**zen3)[0].details.read()["volts"]["0"] == pytest.approx(1.2)


def test_no_voltage_from_zen4(machine):  # noqa: F811
    engine, _clock, _root = machine(name="amd-zen4-epp", number=0x74, volts=1.2)
    assert engine.details.read()["volts"] == {}


def test_a_virtual_machine_has_nothing(machine):  # noqa: F811
    engine, _clock, _root = machine("virtual-machine", number=1)
    chip, found = engine.capabilities()["chip"], engine.details.read()
    assert chip["codename"] == "" and found["volts"] == {} and found["idle"] == []
