"""Fixed frequencies, overclocking and the automatic search."""
import json

import pytest

from acfm.core.engine import Engine
from acfm.core.settings import InvalidSetting, SettingsStore
from acfm.core.tuner import CoolTuner, Measured, Tuner
from acfm.hw.cpu import Cpu
from acfm.hw.overclock import raised
from acfm.hw.volts import decode, encode, lowered
from machines import MACHINES, FakeMsr, KernelSysfs, build, put
from test_engine import TEMP, Clock

ZONE = "sys/class/powercap/intel-rapl:0"
POLICY = "sys/devices/system/cpu/cpufreq/policy0"
MARKER = "overclock-active.json"


def start(root, clock=None):
    fs = KernelSysfs(root)
    return Engine(SettingsStore(root / "settings.json"), fs, clock or Clock(), FakeMsr(fs))


@pytest.fixture
def machine(tmp_path):
    def make(name, **changes):
        build(tmp_path, **{**MACHINES[name], **changes})
        clock = Clock()
        return start(tmp_path, clock), clock, tmp_path
    return make


def number(root, path):
    return int((root / path).read_text())


def ratio(root):
    with open(root / "dev/cpu/0/msr", "rb") as file:
        file.seek(0x1AD)
        return int.from_bytes(file.read(8), "little")


@pytest.mark.parametrize("name", MACHINES)
def test_choices_are_real_and_not_too_slow(tmp_path, name):
    cpu = Cpu(build(tmp_path, **MACHINES[name]))
    for policy in cpu.policies:
        choices = policy.choices()
        assert choices[-1] == policy.hw_max
        assert min(choices) >= min(1_000_000, policy.hw_max)
        assert min(choices) >= policy.hw_max * 0.35
        if policy.listed:
            assert set(choices) <= set(policy.listed)


def test_real_optiplex_choices(tmp_path):
    cpu = Cpu(build(tmp_path, **MACHINES["intel-desktop"]))
    assert cpu.fixed_choices() == {"": list(range(1_200_000, 3_300_001, 100_000))}


@pytest.mark.parametrize("name", [n for n in MACHINES if n != "virtual-machine"])
def test_fixed_frequency_goes_up_and_down(machine, name):
    engine, clock, root = machine(name)
    kind, choices = next(iter(engine.cpu.fixed_choices().items()))
    for khz in (choices[0], choices[-1], choices[len(choices) // 2]):
        snapshot = engine.update_settings({"expert": True, "fixed": {kind: khz}})
        assert snapshot["problems"] == [] and snapshot["reason"] == "fixed"
        assert number(root, f"{POLICY}/scaling_min_freq") == khz
        assert number(root, f"{POLICY}/scaling_max_freq") == khz
    snapshot = engine.update_settings({"fixed": {}})
    assert snapshot["problems"] == []
    assert number(root, f"{POLICY}/scaling_min_freq") == engine.cpu.policies[0].hw_min


def test_guard_is_stronger_than_a_fixed_frequency(machine):
    engine, clock, root = machine("intel-desktop")
    engine.update_settings({"expert": True, "fixed": {"": 3_300_000}})
    put(root, TEMP, 79000)
    for _ in range(4):
        clock.now += 2
        snapshot = engine.tick()
    assert snapshot["guard"]["active"] and snapshot["problems"] == []
    assert number(root, f"{POLICY}/scaling_min_freq") == 2_640_000
    assert number(root, f"{POLICY}/scaling_max_freq") == 2_640_000


@pytest.mark.parametrize("changes", [
    {"fixed": {"": 800_000}}, {"fixed": {"": 5_000_000}}, {"fixed": {"efficiency": 2_000_000}},
    {"overclock": {"pl1": 53, "pl2": 60}}, {"overclock": {"pl1": 20}},
    {"overclock": {"pl1": 50}}, {"overclock": {"steps": 1}}, {"overclock": {"volts": 1}}])
def test_dangerous_values_are_refused(machine, changes):
    engine, _clock, root = machine("intel-desktop")
    with pytest.raises(InvalidSetting):
        engine.update_settings({"expert": True, **changes})
    assert number(root, f"{ZONE}/constraint_0_power_limit_uw") == 35_000_000


def test_nothing_without_accepting_the_risk(machine):
    engine, _clock, _root = machine("intel-desktop")
    for changes in ({"fixed": {"": 2_000_000}}, {"overclock": {"pl1": 40, "pl2": 50}}):
        with pytest.raises(InvalidSetting):
            engine.update_settings(changes)
    with pytest.raises(InvalidSetting):
        engine.try_overclock({"pl1": 40, "pl2": 50}, 30)


def test_trial_ends_by_itself(machine):
    engine, clock, root = machine("intel-unlocked")
    engine.update_settings({"expert": True})
    assert engine.try_overclock({"pl1": 110, "pl2": 130, "steps": 2}, 30)["problems"] == []
    assert number(root, f"{ZONE}/constraint_0_power_limit_uw") == 110_000_000
    assert ratio(root) == 0x2C2C2C2D
    assert (root / MARKER).exists()
    clock.now += 31
    engine.tick()
    assert number(root, f"{ZONE}/constraint_0_power_limit_uw") == 95_000_000
    assert ratio(root) == 0x2A2A2A2B
    assert not (root / MARKER).exists()


def test_trial_is_not_held_back_by_other_settings(machine):
    engine, clock, root = machine("intel-unlocked")
    engine.update_settings({"expert": True, "fixed": {"": 2_000_000}, "max_percent": 50})
    engine.try_overclock({}, 30)
    assert number(root, f"{POLICY}/scaling_max_freq") == 4_300_000
    assert engine.snapshot()["profile"] == "performance"
    clock.now += 31
    engine.tick()
    assert number(root, f"{POLICY}/scaling_max_freq") == 2_000_000


def test_kept_values_end_with_the_service(machine):
    engine, clock, root = machine("intel-unlocked")
    engine.update_settings({"expert": True, "overclock": {"steps": 1}})
    clock.now += 500
    engine.tick()
    assert ratio(root) == 0x2B2B2B2C
    assert engine.close() == []
    assert ratio(root) == 0x2A2A2A2B and not (root / MARKER).exists()
    again = start(root)
    again.tick()  # A clean restart puts them in force again.
    assert ratio(root) == 0x2B2B2B2C


def test_after_a_crash_overclocking_stays_off(machine):
    engine, _clock, root = machine("intel-unlocked")
    engine.update_settings({"expert": True, "overclock": {"pl1": 110, "pl2": 130, "steps": 1}})
    assert json.loads((root / MARKER).read_text())["ratio"]
    again = start(root)  # Without close(): the computer has stopped.
    snapshot = again.tick()
    assert snapshot["expert"]["recovered"] and again.store.values["overclock"] == {}
    assert ratio(root) == 0x2A2A2A2B
    assert again.overclock.limits["pl1"]["stock"] == 95
    assert not (root / MARKER).exists()


def test_overclock_pauses(machine):
    engine, clock, root = machine("intel-unlocked", battery="Charging")
    engine.update_settings({"expert": True, "overclock": {"steps": 1}})
    assert ratio(root) == 0x2B2B2B2C
    put(root, "sys/class/power_supply/AC/online", 0)
    assert engine.tick()["expert"]["pause"] == "battery"
    assert ratio(root) == 0x2A2A2A2B
    put(root, "sys/class/power_supply/AC/online", 1)
    assert engine.tick()["expert"]["pause"] == ""
    engine.update_settings({"guard": False})
    assert engine.tick()["expert"]["pause"] == "guard-off"
    assert ratio(root) == 0x2A2A2A2B
    engine.update_settings({"guard": True})
    put(root, TEMP, 99000)
    for _ in range(4):
        clock.now += 2
        snapshot = engine.tick()
    assert snapshot["expert"]["pause"] == "hot" and ratio(root) == 0x2A2A2A2B


def test_leaving_the_section_resets_everything(machine):
    engine, _clock, root = machine("intel-unlocked")
    engine.update_settings({"expert": True, "overclock": {"steps": 3}, "fixed": {"": 4_300_000}})
    engine.update_settings({"expert": False})
    assert ratio(root) == 0x2A2A2A2B
    assert engine.store.values["fixed"] == engine.store.values["overclock"] == {}


@pytest.mark.parametrize("name, changes, power, steps", [
    ("intel-desktop", {}, "", "locked"), ("intel-desktop", {"locked": True}, "locked", "locked"),
    ("intel-desktop", {"limits": (4095, 4095)}, "unlimited", "locked"),
    ("amd-zen4-epp", {"rapl": False}, "amd", "amd"), ("intel-unlocked", {}, "", ""),
    ("virtual-machine", {}, "missing", "missing")])
def test_reasons(machine, name, changes, power, steps):
    engine, _clock, _root = machine(name, **changes)
    offer = engine.capabilities()["overclock"]
    assert (offer["power_reason"], offer["ratio_reason"]) == (power, steps)


@pytest.mark.parametrize("model, open_", [
    ("Intel Core i5-7500T", False), ("Intel Core i7-8700", False),
    ("Intel Core i7-1165G7", False), ("Intel Core i7-8700K", True),
    ("Intel Core i9-13900KS", True), ("Intel Core Ultra 9 285K", True),
    ("Intel Core i9-13980HX", True), ("Intel Pentium CPU G3258", True)])
def test_only_unlocked_models_get_the_multiplier(machine, model, open_):
    engine, _clock, _root = machine("intel-unlocked", model=model)
    assert bool(engine.capabilities()["overclock"]["steps"]) is open_


def test_saved_values_that_are_not_offered_are_dropped(tmp_path):
    build(tmp_path, **MACHINES["intel-desktop"])
    (tmp_path / "settings.json").write_text(json.dumps(
        {"expert": True, "overclock": {"pl1": 40, "pl2": 50, "steps": 3, "uv": 30}}))
    engine = start(tmp_path)
    assert engine.store.values["overclock"] == {"pl1": 40, "pl2": 50, "uv": 30}


@pytest.mark.parametrize("changes, limit, reason", [
    ({"limits": (200, 200), "made_for": 45, "battery": "Discharging"}, None, "unlimited"),
    ({"limits": (200, 200), "battery": "Discharging"}, None, "unlimited"),
    ({"limits": (157, 157), "battery": "Discharging"}, 157, ""),
    ({"limits": (200, 200), "mmio": 15, "made_for": 15}, 15, ""),
    ({"limits": (200, 253)}, 200, ""), ({"limits": (253, 253), "made_for": 125}, 253, ""),
    ({"limits": (35, 44), "made_for": 35}, 35, "")])
def test_absurd_limits_are_no_limits(machine, changes, limit, reason):
    """200 W on a real laptop: it must not be shown, and never raised."""
    engine, _clock, _root = machine("intel-desktop", **changes)
    facts = engine.capabilities()
    assert facts["power_limit"] == limit
    assert facts["overclock"]["power_reason"] == reason
    assert bool(facts["overclock"]["power"]) == (limit is not None)


def test_secure_boot(tmp_path):
    build(tmp_path, **MACHINES["intel-unlocked"])
    put(tmp_path, "sys/kernel/security/lockdown", "none [integrity] confidentiality")
    assert start(tmp_path).capabilities()["overclock"]["ratio_reason"] == "secure-boot"


def test_raised_leaves_unused_bytes():
    assert raised(0x2A2A, 1) == 0x2B2B
    assert raised(0xFF, 1) == 0xFF


OFFER = {"power": {"pl1": {"stock": 95, "high": 142}, "pl2": {"stock": 119, "high": 178}},
         "steps": 8}


def tune(offer, measure, limit=93):
    tuner, rounds = Tuner(offer, limit), 0
    while tuner.values is not None:
        tuner.feed(measure(tuner.values))
        rounds += 1
        assert rounds < 25
    return tuner


def test_tuner_raises_power_only_when_it_is_the_limit():
    tuner = tune({**OFFER, "steps": 0}, lambda v: Measured(3_060_000, 61, 24))
    assert tuner.best == {} and tuner.ending == "no-gain" and len(tuner.log) == 1

    def held_back(values):
        watts = min(120, values.get("pl1", 95))
        return Measured(3_000_000 + watts * 10_000, 50 + watts / 5, watts)

    tuner = tune({**OFFER, "steps": 0}, held_back)
    assert 110 <= tuner.best["pl1"] <= 142 and tuner.gain > 5


def test_tuner_steps_back_from_a_wrong_result():
    tuner = tune(OFFER, lambda v: Measured(
        4_300_000 + 100_000 * v.get("steps", 0), 70, 60, failed=v.get("steps", 0) > 3))
    assert tuner.best == {"steps": 2} and tuner.ending == "unstable"


def test_tuner_stops_before_the_guard():
    tuner = tune(OFFER, lambda v: Measured(
        4_300_000 + 100_000 * v.get("steps", 0), 80 + 4 * v.get("steps", 0), 60))
    assert tuner.best == {"steps": 1} and tuner.ending == "hot"


def test_tuner_sees_that_the_multiplier_has_no_effect():
    tuner = tune(OFFER, lambda v: Measured(4_300_000, 70, 60))
    assert tuner.best == {} and tuner.ending == "no-gain"


def test_tuner_gives_up_when_the_last_check_fails():
    seen = []

    def measure(values):
        seen.append(values)
        return Measured(4_300_000 + 100_000 * values.get("steps", 0), 70, 60,
                        failed=seen.count(values) > 1)

    tuner = tune(OFFER, measure)
    assert tuner.best == {} and tuner.ending == "unstable"


def offsets(engine):
    return {plane: decode(data) for (_cpu, plane), data
            in engine.overclock.msr.offsets.items()}


def test_offsets_as_other_tools_write_them():
    assert encode(-102) == 0xF3400000  # -100 mV in the guides for Linux
    assert encode(-51) == 0xF9A00000   # -50 mV
    assert all(decode(encode(units)) == units for units in range(-200, 1))
    assert lowered({"0:0": 0}, -50) == {"0:0": 0}  # Never higher.
    assert lowered({"0:0": 0}, 900) == {"0:0": -128}


def test_voltage_goes_down_and_back(machine):
    engine, clock, root = machine("intel-desktop")
    assert engine.capabilities()["overclock"]["volts_reason"] == "off"
    assert engine.overclock.msr.offsets == {}  # Nothing before the risk is accepted.
    engine.update_settings({"expert": True})
    assert engine.capabilities()["overclock"]["volts"] == 125
    assert offsets(engine) == {0: 0, 2: 0}
    assert engine.update_settings({"overclock": {"uv": 50}})["problems"] == []
    assert offsets(engine) == {0: -51, 2: -51}
    assert json.loads((root / MARKER).read_text())["volts"] == {"0:0": 0, "0:2": 0}
    engine.close()
    assert offsets(engine) == {0: 0, 2: 0} and not (root / MARKER).exists()


@pytest.mark.parametrize("changes, reason", [
    ({"mailbox": "ignores"}, "locked"), ({"mailbox": "refuses"}, "locked"),
    ({"mailbox": None}, "locked"), ({"number": 183}, "model")])
def test_voltage_that_cannot_be_changed(machine, changes, reason):
    engine, _clock, _root = machine("intel-desktop", **changes)
    engine.update_settings({"expert": True})
    offer = engine.capabilities()["overclock"]
    assert (offer["volts"], offer["volts_reason"]) == (0, reason)
    with pytest.raises(InvalidSetting):
        engine.update_settings({"overclock": {"uv": 20}})


def test_lower_voltage_stays_when_the_rest_pauses(machine):
    engine, clock, root = machine("intel-unlocked", battery="Charging")
    engine.update_settings({"expert": True, "overclock": {"steps": 1, "uv": 40}})
    put(root, "sys/class/power_supply/AC/online", 0)
    snapshot = engine.tick()
    assert snapshot["expert"]["pause"] == "battery"
    assert snapshot["expert"]["overclock"] == {"uv": 40}
    assert ratio(root) == 0x2A2A2A2B and offsets(engine)[0] == -41


def test_voltage_comes_back_after_sleep(machine):
    engine, clock, _root = machine("intel-desktop")
    engine.update_settings({"expert": True, "overclock": {"uv": 50}})
    engine.overclock.msr.offsets.clear()  # As after sleep.
    for _ in range(16):
        clock.now += 2
        engine.tick()
    assert offsets(engine) == {0: -51, 2: -51}


def test_too_deep_is_refused(machine):
    engine, _clock, _root = machine("intel-desktop")
    with pytest.raises(InvalidSetting):
        engine.update_settings({"expert": True, "overclock": {"uv": 126}})


def busy(root):
    put(root, "proc/stat", "cpu 900 0 100 1100 0 0 0 0")


def test_what_holds_it_back(machine):
    engine, _clock, root = machine("intel-desktop")
    assert engine.tick()["sample"]["held"] is None
    busy(root)
    assert engine.tick()["sample"]["held"] == ["cores"]
    assert engine.history[-1]["held"] == ["cores"]
    assert engine.capabilities()["reasons"] == [
        "heat", "pl1", "pl2", "supply", "cores", "guard", "settings"]


def test_own_limits_are_named_on_amd_too(machine):
    engine, _clock, root = machine("amd-zen4-epp")
    assert engine.capabilities()["reasons"] == ["guard", "settings"]
    busy(root)
    assert engine.tick()["sample"]["held"] == []
    put(root, "proc/stat", "cpu 1900 0 200 1200 0 0 0 0")
    assert engine.update_settings({"max_percent": 60})["sample"]["held"] == ["settings"]


def cool(measure, deepest=125):
    tuner = CoolTuner(deepest)
    while tuner.values is not None:
        tuner.feed(measure(tuner.values.get("uv", 0)))
    return tuner


def test_cool_tuner_gives_some_back():
    tuner = cool(lambda uv: Measured(3e6, 61 - uv / 10, 24 - uv / 20, failed=uv > 70))
    assert tuner.best == {"uv": 50} and tuner.degrees == 5 and tuner.watts == 2.5
    assert cool(lambda uv: Measured(3e6, 60, 24)).best == {"uv": 80}
    assert cool(lambda uv: Measured(3e6, 60, 24, failed=uv > 20)).best == {}
