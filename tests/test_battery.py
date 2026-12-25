"""Batteries: cells, kind, times, and what the BIOS tells about them."""
import struct

import pytest

from acfm.hw.battery import cells_of, dmi_batteries, seconds_to_charge
from acfm.ui.upower import device_path, usual_draw
from machines import MACHINES, build, put
from test_expert import machine  # noqa: F401

BAT = "sys/class/power_supply/BAT0"
LAPTOP = dict(name="intel-hwp-laptop")


def battery(engine):
    return engine.tick()["sample"]["batteries"][0]


@pytest.mark.parametrize("nominal, volts, percent, kind, expected", [
    (11.55, 12.96, 84, "Li-ion", 3), (11.4, 11.0, 20, "Li-poly", 3), (7.6, 8.1, 70, "", 2),
    (10.8, 12.3, 95, "Li-ion", 3), (14.4, 15.9, 80, "Li-ion", 4), (15.4, 16.9, 90, "", 4),
    (3.8, 4.1, 80, "Li-ion", 1), (7.2, 7.1, 5, "Li-ion", 2),
    (12.96, 12.96, 84, "Li-ion", 3),  # The present voltage given as the design.
    (None, 7.4, 30, "", 2), (9.6, 9.9, 60, "NiMH", 8), (12.8, 13.1, 60, "LiFe", 4),
    (None, None, 50, "Li-ion", None), (0, 0, 0, "", None)])
def test_cells_in_a_row(nominal, volts, percent, kind, expected):
    assert cells_of(nominal, volts, percent, kind)[0] == expected


def test_charging_slows_down_near_the_end():
    # Up to 80 % the present power stays: 30 Wh * 0.3 / 20 W = 27 minutes.
    assert seconds_to_charge(30, 0.5, 0.8, 20) == pytest.approx(1620)
    whole = seconds_to_charge(30, 0.8, 1.0, 20)
    assert 2 * 1080 < whole < 3 * 1080
    # The same battery a little later: less power, but the same end.
    assert seconds_to_charge(30, 0.9, 1.0, 20 * 0.575) == pytest.approx(
        whole - seconds_to_charge(30, 0.8, 0.9, 20), rel=0.02)
    assert seconds_to_charge(30, 1.0, 1.0, 5) is None
    assert seconds_to_charge(30, 0.5, 1.0, 0) is None


def test_times_and_facts(machine):  # noqa: F811
    engine, _clock, _root = machine(**LAPTOP, battery="Discharging", battery_facts={
        "energy_now": 23500000, "voltage_min_design": 11550000, "technology": "Li-ion",
        "manufacturer": "HP", "manufacture_year": 2021, "manufacture_month": 3})
    found = battery(engine)
    assert found["to_empty"] == pytest.approx(3600 * 23.5 / 11.4)
    assert found["to_full"] is None and found["made"] == "2021-03"
    assert (found["cells"], found["beside"], found["built_in"]) == (3, 1, True)
    assert found["cell_volts"] == pytest.approx(3.85)
    assert found["charge_full"] == pytest.approx(47 / 11.55)


def test_a_battery_that_counts_in_ampere_hours(machine):  # noqa: F811
    engine, clock, root = machine(**LAPTOP, ac=1, battery="Charging", battery_facts={
        "energy_full": None, "energy_full_design": None, "power_now": None,
        "current_now": 2000000, "voltage_now": 11100000, "voltage_min_design": 10800000,
        "charge_now": 2200000, "charge_full": 4400000, "charge_full_design": 5200000,
        "technology": "Li-ion", "capacity": 50})
    found = battery(engine)
    assert found["watts"] == pytest.approx(22.2)
    assert found["energy_design"] == pytest.approx(56.16)
    assert found["health"] == pytest.approx(84.6, abs=0.1)
    assert (found["cells"], found["beside"], found["built_in"]) == (3, 2, False)
    assert found["to_full"] > 3600 * found["energy_full"] * 0.5 / 22.2
    # A limit is the end of the way.
    put(root, f"{BAT}/charge_control_end_threshold", 80)
    clock.now += 2
    assert battery(engine)["to_full"] == pytest.approx(3600 * 47.52 * 0.3 / 22.2, rel=0.01)
    # One jump of the power moves the forecast only a little.
    put(root, f"{BAT}/current_now", 4000000)
    clock.now += 2
    assert battery(engine)["calm"] == pytest.approx(22.2, rel=0.05)
    put(root, f"{BAT}/capacity", 80)
    put(root, f"{BAT}/charge_now", 3520000)
    clock.now += 2
    assert battery(engine)["to_full"] is None


def test_acpi_knows_what_can_be_taken_out(machine):  # noqa: F811
    engine, _clock, root = machine(**LAPTOP, battery="Discharging", battery_facts={
        "voltage_min_design": 11550000})
    put(root, f"{BAT}/device/eject", "")
    engine.sensors.batteries._facts.clear()
    found = battery(engine)
    assert (found["built_in"], found["built_in_source"]) == (False, "acpi")


def record(kind, body, *words):
    return struct.pack("<BBH", kind, 4 + len(body), 1) + body + b"".join(
        w.encode() + b"\0" for w in words) + (b"\0" if words else b"\0\0")


def test_the_bios_tells_place_and_date(tmp_path):
    body = bytes((1, 2, 3, 0, 0, 6)) + bytes(16)
    data = record(0, bytes(4)) + record(
        22, body, "Internal Battery", "Hewlett-Packard", "07/15/2020") + record(127, b"")
    assert dmi_batteries(data) == [{"location": "Internal Battery", "maker": "Hewlett-Packard",
                                    "made": "2020-07", "chemistry": "Li-ion"}]
    packed = bytearray(body)
    packed[2], packed[0x12 - 4:0x14 - 4] = 0, ((2019 - 1980) << 9 | 11 << 5 | 4).to_bytes(
        2, "little")
    assert dmi_batteries(record(22, bytes(packed), "A", "B"))[0]["made"] == "2019-11"
    for broken in (b"", b"\x16", data[:40], b"\x16\x02\0\0" * 9, bytes(200)):
        dmi_batteries(broken)
    fs = build(tmp_path, **{**MACHINES["intel-hwp-laptop"], "battery_facts": {
        "voltage_min_design": 10800000}})
    (tmp_path / "sys/firmware/dmi/tables").mkdir(parents=True)
    (tmp_path / "sys/firmware/dmi/tables/DMI").write_bytes(data)
    from acfm.hw.battery import Batteries
    found = Batteries(fs, lambda: 0).read(f"/{BAT}")
    assert (found["built_in"], found["built_in_source"], found["maker"]) == (
        True, "bios", "Hewlett-Packard")


def test_usual_draw_ignores_charging_and_nights():
    rows = [(t * 60, 8.0, 2) for t in range(10)] + [(600 + t * 60, 30.0, 1) for t in range(9)]
    assert usual_draw(rows) == pytest.approx(8.0)
    assert usual_draw([(0, 90.0, 2), (90000, 8.0, 2), (90060, 8.0, 2)]) is None
    assert usual_draw([]) is None
    assert device_path("BAT1").endswith("/battery_BAT1")


def test_a_report_never_holds_the_serial_number(machine):  # noqa: F811
    from acfm.core.report import _battery
    engine, _clock, _root = machine(**LAPTOP, battery="Discharging", battery_facts={
        "serial_number": "SECRET-77", "voltage_min_design": 11550000})
    found = battery(engine)
    assert found["serial"] == "SECRET-77"
    line = _battery(found)
    assert "SECRET" not in line and "cells 3x1" in line


def test_a_battery_that_says_almost_nothing(machine):  # noqa: F811
    from acfm.core.report import _battery
    engine, _clock, _root = machine(**LAPTOP, battery="Unknown", battery_facts={
        "voltage_now": None, "power_now": None, "energy_full": None,
        "energy_full_design": None, "capacity": None})
    assert "? W" in _battery(battery(engine))
