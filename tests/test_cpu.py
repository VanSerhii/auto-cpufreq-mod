import pytest

from acfm.hw.cpu import CPU_DIR, PROFILES, Cpu, clean_model
from machines import MACHINES, build

WITH_DRIVER = [n for n in MACHINES if n != "virtual-machine"]


def policy(fs, name, index=0):
    return fs.read(f"{CPU_DIR}/cpufreq/policy{index}/{name}")


@pytest.mark.parametrize("name", WITH_DRIVER)
@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("turbo", [True, False])
def test_every_profile_applies_on_every_machine(tmp_path, name, profile, turbo):
    fs = build(tmp_path, **MACHINES[name])
    cpu = Cpu(fs)
    # Coming from "performance" is the hard case: it locks EPP.
    assert cpu.apply("performance") == []
    assert cpu.apply(profile, turbo=turbo) == []
    if cpu.has_turbo:
        assert cpu.turbo() is turbo


@pytest.mark.parametrize("name", WITH_DRIVER)
def test_powersave_governor_only_where_it_is_dynamic(tmp_path, name):
    fs = build(tmp_path, **MACHINES[name])
    cpu = Cpu(fs)
    cpu.apply("power-saver", turbo=False)
    expected = cpu.control == "active"
    assert (policy(fs, "scaling_governor") == "powersave") is expected


@pytest.mark.parametrize("name", WITH_DRIVER)
def test_frequency_can_always_fall_to_the_hardware_minimum(tmp_path, name):
    fs = build(tmp_path, **MACHINES[name])
    cpu = Cpu(fs)
    for profile in PROFILES:
        cpu.apply(profile)
        assert policy(fs, "scaling_min_freq") == policy(fs, "cpuinfo_min_freq")


@pytest.mark.parametrize("name", WITH_DRIVER)
def test_restore_returns_the_original_state(tmp_path, name):
    fs = build(tmp_path, **MACHINES[name])
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    before = {p: p.read_text().strip() for p in files}
    cpu = Cpu(fs)
    cpu.apply("performance", turbo=False, max_percent=50)
    assert cpu.restore() == []
    assert {p: p.read_text().strip() for p in files} == before


def test_epp_and_epb(tmp_path):
    fs = build(tmp_path / "a", **MACHINES["amd-zen4-epp"])
    Cpu(fs).apply("power-saver")
    assert policy(fs, "energy_performance_preference") == "power"
    fs = build(tmp_path / "b", **MACHINES["intel-active-no-hwp"])
    Cpu(fs).apply("power-saver")
    assert fs.read(f"{CPU_DIR}/cpu0/power/energy_perf_bias") == "15"


def test_hybrid_limits_follow_each_core_type(tmp_path):
    fs = build(tmp_path, **MACHINES["intel-hybrid"])
    cpu = Cpu(fs)
    cpu.apply("balanced", max_percent=50)
    assert policy(fs, "scaling_max_freq", 0) == "2350000"
    assert policy(fs, "scaling_max_freq", 19) == "1750000"
    facts = cpu.describe()
    assert facts["cores"] == 14 and facts["threads"] == 20
    assert facts["kinds"]["0"] == "performance"
    assert facts["kinds"]["19"] == "efficiency"


def test_refused_write_is_reported(tmp_path):
    fs = build(tmp_path, **MACHINES["intel-hwp-laptop"])
    cpu = Cpu(fs)
    original = fs.write

    def write(path, value):
        if path.endswith("no_turbo"):
            raise OSError(1, "Operation not permitted")
        original(path, value)

    fs.write = write
    assert any("no_turbo" in p for p in cpu.apply("power-saver", turbo=False))


def test_virtual_machine_has_no_control(tmp_path):
    cpu = Cpu(build(tmp_path, **MACHINES["virtual-machine"]))
    assert cpu.control == "none" and cpu.turbo() is None
    assert cpu.apply("balanced") == ["no-driver"]


def test_model_names():
    assert clean_model("Intel(R) Core(TM) i5-7500T CPU @ 2.70GHz") == "Intel Core i5-7500T"
    assert clean_model("AMD Ryzen 5 5600X 6-Core Processor") == "AMD Ryzen 5 5600X"
    assert clean_model("AMD Ryzen 7 7840U w/ Radeon 780M Graphics").startswith(
        "AMD Ryzen 7 7840U")


def test_unknown_profile_is_an_error(tmp_path):
    cpu = Cpu(build(tmp_path, **MACHINES["intel-hybrid"]))
    with pytest.raises(ValueError):
        cpu.apply("--help")
