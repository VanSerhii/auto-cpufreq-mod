"""The maker's mode for cooling, the fan, and the quick reaction of Intel."""
import pytest

from acfm.hw.platform import Platform
from machines import MACHINES, build, put
from test_expert import machine  # noqa: F401
from test_engine import TEMP

PROFILE = "sys/firmware/acpi/platform_profile"
QUICK = "sys/devices/system/cpu/intel_pstate/hwp_dynamic_boost"


def text(root, path):
    return (root / path).read_text().strip()


@pytest.mark.parametrize("choices, expected", [
    ("low-power balanced performance", ("low-power", "balanced", "performance")),
    ("cool quiet balanced performance", ("quiet", "balanced", "performance")),
    ("quiet balanced balanced-performance max-power",
     ("quiet", "balanced", "balanced-performance")),
    ("cool performance", ("cool", "cool", "performance"))])
def test_modes_find_their_match(tmp_path, choices, expected):
    fs = build(tmp_path, **{**MACHINES["intel-desktop"], "platform": choices})
    platform = Platform(fs)
    assert tuple(map(platform.match, ("power-saver", "balanced", "performance"))) == expected


def test_profile_follows_the_mode(machine):  # noqa: F811
    engine, _clock, root = machine("intel-desktop")
    for mode, name in (("power-saver", "quiet"), ("performance", "performance"),
                       ("balanced", "balanced")):
        assert engine.update_settings({"mode": mode})["problems"] == []
        assert text(root, PROFILE) == name
    engine.update_settings({"mode": "performance"})
    assert engine.close() == [] and text(root, PROFILE) == "balanced"


def test_fn_key_wins_until_the_mode_changes(machine):  # noqa: F811
    engine, clock, root = machine("intel-desktop")
    engine.update_settings({"mode": "balanced"})
    put(root, PROFILE, "quiet")
    for _ in range(8):
        clock.now += 2
        snapshot = engine.tick()
    assert text(root, PROFILE) == "quiet"
    assert snapshot["platform"] == {"now": "quiet", "by_hand": True}
    engine.update_settings({"mode": "performance"})
    assert text(root, PROFILE) == "performance"


def test_hands_off_and_fixed_choice(machine):  # noqa: F811
    engine, _clock, root = machine("intel-desktop")
    engine.update_settings({"platform": "keep", "mode": "performance"})
    assert text(root, PROFILE) == "balanced"
    engine.update_settings({"platform": "cool"})
    assert text(root, PROFILE) == "cool"


def test_heat_ends_the_silence(machine):  # noqa: F811
    engine, clock, root = machine("intel-desktop")
    engine.update_settings({"mode": "power-saver"})
    assert text(root, PROFILE) == "quiet"
    put(root, TEMP, 79000)
    for _ in range(4):
        clock.now += 2
        engine.tick()
    assert text(root, PROFILE) == "cool"


def test_unreadable_profile_is_asked_once(tmp_path):
    fs = build(tmp_path, **MACHINES["intel-desktop"])
    asked, read = [], fs.read

    def failing(path, default=None):
        if path == "/" + PROFILE:
            asked.append(path)
            return default
        return read(path, default)

    fs.read = failing
    platform = Platform(fs)
    for _ in range(20):
        assert platform.apply("auto", "performance") == []
    assert len(asked) == 1 and (tmp_path / PROFILE).read_text() == "performance"
    assert platform.state()["by_hand"] is False


def test_newer_interface_alone(tmp_path):
    fs = build(tmp_path, **{**MACHINES["intel-desktop"], "platform": ""})
    folder = "sys/class/platform-profile/platform-profile-0"
    put(tmp_path, f"{folder}/choices", "quiet balanced custom")
    put(tmp_path, f"{folder}/profile", "custom")
    platform = Platform(fs)
    assert platform.choices == ["quiet", "balanced"]
    platform.apply("auto", "power-saver")
    assert text(tmp_path, f"{folder}/profile") == "quiet" and platform.stock is None


def test_fan(machine):  # noqa: F811
    engine, clock, root = machine("intel-desktop")
    assert engine.tick()["sample"]["fan"] == 1450  # Not the one of the graphics card.
    put(root, "sys/class/hwmon/hwmon4/fan1_input", 0)
    assert engine.tick()["sample"]["fan"] == 1450  # Not asked again so soon.
    clock.now += 7
    assert engine.tick()["sample"]["fan"] == 0


def test_quick_reaction_only_on_mains(machine):  # noqa: F811
    engine, _clock, root = machine("intel-desktop", battery="Charging", ac=1)
    engine.tick()
    assert text(root, QUICK) == "1"
    put(root, "sys/class/power_supply/AC/online", 0)
    engine.tick()
    assert text(root, QUICK) == "0"
    put(root, "sys/class/power_supply/AC/online", 1)
    engine.update_settings({"quick": False})
    assert text(root, QUICK) == "0"
    engine.update_settings({"quick": True, "mode": "power-saver"})
    assert text(root, QUICK) == "0"
    engine.update_settings({"mode": "balanced"})
    engine.close()
    assert text(root, QUICK) == "0"


def test_a_computer_without_fan_data_lists_its_sensors(machine):
    engine, _clock, _root = machine("intel-desktop", fan=None, platform="")
    facts = engine.capabilities()
    assert facts["has_fan"] is False and facts["platform"] == []
    assert "coretemp" in facts["sensor_chips"]
