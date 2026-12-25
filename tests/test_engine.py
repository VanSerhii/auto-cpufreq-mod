import pytest

from acfm.core.engine import Engine, decide
from acfm.core.guard import ThermalGuard, default_limit
from acfm.core.settings import DEFAULTS, InvalidSetting, SettingsStore, validate
from machines import MACHINES, build, put

TEMP = "sys/class/hwmon/hwmon1/temp1_input"


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


@pytest.fixture
def machine(tmp_path):
    def make(name, **changes):
        fs = build(tmp_path, **{**MACHINES[name], **changes})
        clock = Clock()
        engine = Engine(SettingsStore(tmp_path / "settings.json"), fs, clock)
        return engine, clock, tmp_path
    return make


def settings(**changes):
    return {**DEFAULTS, **changes}


def test_priorities():
    assert decide(settings(), True, False).profile == "balanced"
    assert decide(settings(), False, False).profile == "power-saver"
    assert decide(settings(app_rules=True), False, True).reason == "app"
    chosen = decide(settings(mode="power-saver", app_rules=True), True, True)
    assert (chosen.profile, chosen.reason) == ("power-saver", "manual")
    assert decide(settings(mode="balanced"), False, False).profile == "balanced-battery"


def test_guard_beats_performance_and_forced_turbo():
    result = decide(settings(mode="performance", turbo="on"), True, False, 65)
    assert result.turbo is False and result.max_percent == 65


def test_user_limit_stays_when_it_is_lower_than_the_guard():
    assert decide(settings(max_percent=40), True, False, 80).max_percent == 40
    apart = settings(max_percent=90, battery_percent=60)
    assert decide(apart, True, False).max_percent == 90
    assert decide(apart, False, False).max_percent == 60
    assert decide(apart, False, False, 50).max_percent == 50
    assert decide(settings(max_percent=90), False, False).max_percent == 90


def test_guard_ignores_short_peaks_and_steps_back():
    guard = ThermalGuard()
    guard.update(96, 90, 0)
    guard.update(70, 90, 2)
    assert not guard.active
    for second in range(10, 15):
        guard.update(96, 90, second)
    assert guard.max_percent == 80
    for second in range(15, 45):
        guard.update(96, 90, second)
    assert guard.max_percent == 50
    guard.update(85, 90, 46)  # Between the two thresholds: stay.
    assert guard.max_percent == 50
    for second in range(50, 100):
        guard.update(60, 90, second)
    assert not guard.active


def test_guard_keeps_its_step_when_the_sensor_disappears():
    guard = ThermalGuard()
    for second in range(6):
        guard.update(99, 90, second)
    assert guard.active
    for second in range(6, 60):
        guard.update(None, 90, second)
    assert guard.active


def test_default_limit():
    assert default_limit(100) == 93
    assert default_limit(None) == 90


def test_guard_really_lowers_the_frequency(machine):
    engine, clock, root = machine("intel-hybrid")
    engine.tick()
    put(root, TEMP, 99000)
    for _ in range(4):
        clock.now += 2
        snapshot = engine.tick()
    assert snapshot["guard"]["active"] and snapshot["problems"] == []
    assert snapshot["cpu"]["limit_khz"] == 3760000
    assert snapshot["cpu"]["turbo"] is False


def test_unplugging_switches_the_profile(machine):
    engine, clock, root = machine("intel-hwp-laptop", battery="Charging", ac=1)
    assert engine.tick()["profile"] == "balanced"
    put(root, "sys/class/power_supply/AC/online", 0)
    snapshot = engine.tick()
    assert (snapshot["profile"], snapshot["reason"]) == ("power-saver", "battery")


def test_app_rules_match_whole_names(machine):
    engine, clock, root = machine("amd-zen4-epp")
    put(root, "proc/501/comm", "jobs")
    assert engine.update_settings({"app_rules": True, "apps": ["obs"]})["app"] == ""
    put(root, "proc/502/comm", "obs")
    clock.now += 6
    snapshot = engine.tick()
    assert snapshot["app"] == "obs" and snapshot["profile"] == "performance"


def test_changed_values_are_repaired(machine):
    engine, _clock, root = machine("intel-hwp-laptop")
    engine.tick()
    path = "sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference"
    put(root, path, "performance")  # As firmware may do after sleep.
    engine.tick()
    assert (root / path).read_text() == "power"


def test_power_comes_from_the_energy_counter(machine):
    engine, clock, root = machine("amd-zen4-epp")
    engine.tick()
    clock.now += 2
    put(root, "sys/class/powercap/intel-rapl:0/energy_uj", 1000000 + 31000000)
    assert engine.tick()["sample"]["power"] == pytest.approx(15.5)
    clock.now += 2
    put(root, "sys/class/powercap/intel-rapl:0/energy_uj", 0)  # Wrapped.
    assert engine.tick()["sample"]["power"] > 0


def test_missing_sensors_are_none(machine):
    engine, _clock, _root = machine("virtual-machine")
    snapshot = engine.tick()
    assert snapshot["sample"]["temperature"] is None
    assert snapshot["sample"]["power"] is None
    assert snapshot["guard"]["available"] is False


def test_cpu_temperature_is_not_the_disk(machine):
    engine, _clock, _root = machine("amd-zen4-epp")
    assert engine.tick()["sample"]["temperature"] == 45


def test_mouse_battery_is_ignored(machine):
    engine, _clock, _root = machine("intel-hwp-laptop")
    assert [b["name"] for b in engine.tick()["sample"]["batteries"]] == ["BAT0"]


@pytest.mark.parametrize("bad", [
    {"mode": "turbo; rm"}, {"max_percent": 5}, {"max_percent": True},
    {"guard": 1}, {"unknown": 1}, {"apps": "steam"}, {"apps": [""]}, ["mode"],
])
def test_bad_settings_are_refused(bad):
    with pytest.raises(InvalidSetting):
        validate(bad)


def test_settings_survive_a_restart_and_a_damaged_file(tmp_path):
    path = tmp_path / "settings.json"
    SettingsStore(path).update({"mode": "performance", "guard_limit": 85})
    assert SettingsStore(path).values["mode"] == "performance"
    path.write_text('{"mode": "nonsense", "guard_limit": 80}')
    values = SettingsStore(path).values
    assert (values["mode"], values["guard_limit"]) == ("auto", 80)
    path.write_text("{broken")
    assert SettingsStore(path).values == DEFAULTS
