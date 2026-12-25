"""Finding the fan of a laptop in its own tables, and in the list of models."""
import pytest

from acfm.core import report
from acfm.hw import aml, ec_fan
from acfm.hw.ec_fan import EcFan, places
from acfm.hw.laptops import FANS
from machines import KernelSysfs, put
from test_ec_fan import controller, engine, laptop


def length(size):
    """The package length of AML, which counts itself."""
    if size + 1 < 64:
        return bytes([size + 1])
    size += 2
    return bytes([0x40 | size & 15, size >> 4])


def bits(count):
    return bytes([count]) if count < 64 else bytes([0x40 | count & 15, count >> 4]) \
        if count < 4096 else bytes([0x80 | count & 15, count >> 4 & 255, count >> 12])


def table(*fields, kind=3, base=0, uses=(), extra=b""):
    """[(name, byte, bits)]"""
    start = bytes([base]) if base < 2 else b"\x0c" + base.to_bytes(4, "little")
    code = b"\x5b\x80\\/\x02_SB_ERAM" + bytes([kind]) + start + b"\x0b\xff\x00"
    body, at = b"\\/\x02_SB_ERAM\x01", 0
    for name, place, count in fields:
        if place * 8 > at:
            body += b"\x00" + bits(place * 8 - at)
        body += name.encode() + bits(count)
        at = place * 8 + count
    code += b"\x5b\x81" + length(len(body)) + body
    code += b"".join(b"\x78\x0c" + n.to_bytes(4, "little") for n in uses)
    return b"DSDT" + bytes(32) + code + extra


def speeds(way, memory):
    return [meaning(bytes(memory.get(start + i, 0) for i in range(count)))
            for start, count, meaning in way.speeds]


@pytest.mark.parametrize("maker, code, memory, wanted", [
    ("hp", table(("FRPM", 0x11, 8)), {0x11: 27}, [2700]),
    ("hp", table(("FRPM", 0x811, 8), kind=0, base=0xFE0B0000), {0x11: 27}, [2700]),
    ("hp", table(("RPM1", 0xB2, 8), ("RPM2", 0xB3, 8), uses=(480_000,)), {0xB2: 160}, [3000]),
    ("hp", table(("RPM1", 0xB0, 8), ("RPM2", 0xB1, 8), ("RPM3", 0xB2, 8), ("RPM4", 0xB3, 8),
                 uses=(480_000,)), {0xB0: 160, 0xB2: 200}, [3000, 2400]),
    ("hewlett-packard", table(("FRDC", 0x2E, 8), uses=(0x3C000,)), {0x2E: 80}, [3072]),
    ("lenovo", table(("FANS", 6, 8), ("BUSG", 7, 1)), {6: 31}, [3100]),
    ("lenovo", table(("ERPM", 6, 8), kind=0, base=0xFE0B0300), {6: 31}, [3100]),
    ("lenovo", table(("FANS", 6, 8), ("FA2S", 7, 8)), {6: 31, 7: 29}, [3100, 2900]),
    ("asustek", table(("TAH0", 0x93, 16), ("TAH1", 0x95, 16), uses=(0x41CDB4,)),
     {0x93: 0xD0, 0x94: 2}, [2994, 0]),
    ("toshiba", table(("FSP2", 0x5A, 16), ("FSPD", 0x5C, 16), uses=(0xF0000,)),
     {0x5C: 0x90, 0x5D: 1}, [2457, 0]),
    ("gigabyte", table(("RPM1", 0xFC, 16), ("RPM2", 0xFE, 16)),
     {0xFC: 0x09, 0xFD: 0xC4, 0xFE: 8, 0xFF: 0}, [2500, 2048]),
    ("sony", table(("FRPM", 0x58, 16)), {0x58: 0xC4, 0x59: 9}, [2500]),
])
def test_what_the_tables_tell(maker, code, memory, wanted):
    way = places([code], maker)
    assert not way.percent
    got = speeds(way, memory)
    assert got == wanted


@pytest.mark.parametrize("maker, code", [
    ("dell", table(("FANS", 6, 8))),  # The same name of another maker.
    ("lenovo", table(("FANS", 0x95, 8))), ("lenovo", table(("FANS", 0x31, 2))),
    ("hp", table(("RPM1", 0xB2, 8), ("RPM2", 0xB3, 8))),  # No proof of the formula.
    ("hp", table(("RPM1", 0xB2, 8), ("RPM2", 0xB8, 8), uses=(480_000,))),
    ("asustek", table(("TAH0", 0x93, 16), uses=(0x41CDB4,), extra=b"RTAH")),
    ("hp", b""), ("hp", b"DSDT" + bytes(40)),
])
def test_nothing_is_guessed(maker, code):
    assert places([code], maker) is None


def test_broken_tables_do_no_harm():
    good = table(("FANS", 6, 8), ("LONG", 0x90, 200))
    assert [f[0] for f in aml.fields(good)] == ["FANS", "LONG"]
    for end in range(len(good)):
        aml.fields(good[:end])
    for at in range(36, len(good)):
        aml.fields(good[:at] + b"\xff" + good[at + 1:])


def ideapad(root, code=None):
    laptop(root, "LNVNB161216", "LENOVO")
    put(root, "sys/class/dmi/id/sys_vendor", "LENOVO")
    put(root, "sys/class/dmi/id/product_name", "80E5x")
    path = root / "sys/firmware/acpi/tables/DSDT"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(code or table(("FANS", 6, 8), ("FA2S", 7, 8)))


def test_a_fan_from_the_tables_appears_when_it_turns(tmp_path):
    ideapad(tmp_path)
    loaded = []

    def load(name):
        loaded.append(name)
        controller(tmp_path, {})

    machine, clock = engine(tmp_path, load)
    assert loaded == ["ec_sys"]
    assert not machine.capabilities()["has_fan"]
    assert machine.snapshot()["sample"]["fan"] is None
    controller(tmp_path, {6: 24, 7: 26})
    clock.now += 10
    assert machine.tick()["sample"]["fan"] == 2600
    assert machine.capabilities()["has_fan"]
    fans = [s for s in machine.details.read()["sensors"] if s["kind"] == "fan"]
    assert [(f["value"], f["main"]) for f in fans] == [(2400, True), (2600, False)]
    controller(tmp_path, {})
    clock.now += 10
    assert machine.tick()["sample"]["fan"] == 0


def test_a_driver_that_works_comes_first(tmp_path):
    ideapad(tmp_path)
    put(tmp_path, "sys/class/hwmon/hwmon9/name", "lenovo_wmi")
    put(tmp_path, "sys/class/hwmon/hwmon9/fan1_input", 2150)
    controller(tmp_path, {6: 24})
    machine, clock = engine(tmp_path)
    assert machine.snapshot()["sample"]["fan"] == 2150
    put(tmp_path, "sys/class/hwmon/hwmon9/fan1_input", 0)
    clock.now += 10
    assert machine.tick()["sample"]["fan"] == 0


def listed(root, name, maker="Acer"):
    laptop(root, "Ironman_SK", maker)
    put(root, "sys/class/dmi/id/sys_vendor", maker)
    put(root, "sys/class/dmi/id/product_name", name)


def test_a_percentage_from_the_list(tmp_path):
    ((place, size, low, high),) = FANS["acer aspire a315-55g"]
    assert (size, low, high) == (1, 10, 99)
    listed(tmp_path, "Aspire A315-55G")
    controller(tmp_path, {place: 55})
    machine, clock = engine(tmp_path)
    sample = machine.snapshot()["sample"]
    assert sample["fan"] is None and sample["fan_percent"] == 51
    assert machine.capabilities()["has_fan"]
    sensor = next(s for s in machine.details.read()["sensors"] if s["chip"] == "controller")
    assert (sensor["kind"], sensor["value"]) == ("fan_percent", 51)
    controller(tmp_path, {place: 10})
    clock.now += 10
    assert machine.tick()["sample"]["fan_percent"] == 0
    controller(tmp_path, {place: 250})  # Far above the full speed: nonsense.
    clock.now += 10
    assert machine.tick()["sample"]["fan_percent"] is None


def test_the_lower_number_may_be_the_faster(tmp_path):
    ((place, _size, low, high),) = FANS["acer aspire 5738g"]
    assert low > high
    listed(tmp_path, "Aspire 5738G")
    controller(tmp_path, {place: high})
    fan = EcFan(KernelSysfs(tmp_path), laptop=True)
    fan.try_out()
    assert fan.read() == [100] and fan.percent


def test_the_list_is_sound():
    assert len(FANS) > 400
    for name, fans in FANS.items():
        assert name == name.lower().strip() and len(name) > 4 and fans
        for place, size, low, high in fans:
            assert 0 <= place <= 256 - size and size in (1, 2) and low != high


def test_a_desktop_is_not_asked(tmp_path):
    ideapad(tmp_path)
    assert not EcFan(KernelSysfs(tmp_path), laptop=False).ways


def test_the_report_helps_to_add_a_laptop(tmp_path):
    ideapad(tmp_path, table(("CFAN", 0x44, 8), ("TEMP", 0x50, 8)))
    machine, _clock = engine(tmp_path)
    facts = machine.capabilities()
    assert facts["fan_source"] == "place unknown; names: CFAN 0x44/8"
    assert "CFAN 0x44/8" in report.collect(facts, None)


def test_words():
    from acfm.ui import labels
    assert "51" in labels.fan({"fan": None, "fan_percent": 51})
    assert labels.fan({"fan": 2400, "fan_percent": None}) == labels.turns(2400)
    assert ec_fan.share(10, 99)(bytes([10])) == 0


@pytest.mark.parametrize("case, battery, wanted", [
    (10, True, True), (10, False, True), (31, True, True),  # A laptop without its battery
    (3, False, False), (35, True, False),  # A desktop with some other battery
    (None, True, True), (None, False, False), (2, True, True)])
def test_laptop_or_desktop(tmp_path, case, battery, wanted):
    from acfm.hw.battery import is_laptop
    if case:
        put(tmp_path, "sys/class/dmi/id/chassis_type", case)
    if battery:
        put(tmp_path, "sys/class/power_supply/BAT0/type", "Battery")
    assert is_laptop(KernelSysfs(tmp_path)) is wanted


@pytest.mark.parametrize("facts", [{"laptop": True}, {"laptop": False}])
def test_no_fan_seems_to_turn_backwards(facts):
    from acfm.ui.scenes import BLADES, fan_pace
    blades = BLADES if facts["laptop"] else 7
    assert fan_pace(9900, facts["laptop"]) / 60 < 0.5 / blades
    assert fan_pace(0, facts["laptop"]) == 0
