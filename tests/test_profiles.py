"""Profiles: the file, what is refused, the comparison, and whose responsibility it is."""
import random
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from acfm.core import profiles
from acfm.core.profiles import Library, ProfileError, compare, dump, parse
from acfm.core.settings import DEFAULTS, validate

ROOT = Path(__file__).parent.parent
NIGHT = {"on": True, "from": 1320, "to": 420, "days": [0, 6], "profile": "power-saver",
         "mains": False}
FULL = {**DEFAULTS, "schedule": [NIGHT], "charge_limit": 80, "apps": ["a b", 'q"\\']}
LAPTOP = {"charge": "percent", "has_turbo": True, "platform": ["quiet", "balanced"],
          "temp_critical": 100}
HEAD = '[profile]\nformat = 1\nname = "x"\n'


def refused(text):
    with pytest.raises(ProfileError) as caught:
        parse(text if isinstance(text, bytes) else text.encode())
    return caught.value.kind


@pytest.mark.parametrize("settings", [DEFAULTS, FULL, {**FULL, "schedule": []}])
def test_nothing_is_lost_on_the_way(settings):
    made = profiles.of_settings('Тихо "1"', settings, note="a\nb", computer="HP", processor="i3")
    again = parse(dump(made).encode())
    assert again.values == {key: settings[key] for key in profiles.PORTABLE}
    assert (again.name, again.note, again.computer, again.processor) == (
        'Тихо "1"', "a b", "HP", "i3")
    assert not again.ignored


def test_what_could_harm_never_gets_in():
    dangerous = {**DEFAULTS, "expert": True, "overclock": {"uv": 100}, "fixed": {"": 5_000_000},
                 "board_drivers": ["it87"]}
    text = dump(profiles.of_settings("x", dangerous))
    assert not any(word in text for word in ("expert", "uv", "fixed", "it87", "5000000"))
    found = parse((HEAD + "[expert]\noverclock = {uv = 100}\nexpert = true\n"
                   "[speed]\nturbo = 'on'\n").encode())
    assert found.values == {"turbo": "on"}
    assert found.ignored == ["expert.expert", "expert.overclock"]


def test_a_part_changes_only_that_part():
    made = profiles.of_settings("x", FULL, ["battery"])
    assert made.values == {"charge_limit": 80}
    found = compare(DEFAULTS, parse(dump(made).encode()), LAPTOP)
    assert profiles.changes(found) == {"charge_limit": 80}


@pytest.mark.parametrize("text, kind", [
    (b"\xff\xfe\x00", "text"), ("", "unknown"), ("hello", "unknown"), ("[modes]\nmode='auto'",
     "unknown"), ("x" * 70_000, "large"), (HEAD, "empty"),
    (HEAD.replace("1", "2"), "newer"), (HEAD.replace("= 1", "= true"), "unknown"),
    (HEAD + "[speed]\nhighest_percent = 5", "value"), (HEAD + "[speed]\nturbo = 7", "value"),
    (HEAD + "[speed]\nturbo = []", "value"), (HEAD + "[modes]\nmode = {}", "value"),
    (HEAD + "[guard]\nlimit = 200", "value"), (HEAD + "[battery]\ncharge_limit = 5", "value"),
    (HEAD + "[programs]\nnames = [1]", "value"), (HEAD + "[warnings]\ntoo_hot = 1", "value"),
    ("schedule = 5\n" + HEAD, "value"), ("schedule = [5]\n" + HEAD, "value"),
    (HEAD + "[[schedule]]\nfrom='25:00'\nto='1:00'\nmode='balanced'", "value"),
    (HEAD + "[[schedule]]\nfrom='5:00'\nto='1:00'\nmode='auto'", "value"),
    (HEAD + "[[schedule]]\nfrom='5:00'\nto='1:00'\nmode='balanced'\ndays=['x']", "value"),
    (HEAD + "[[schedule]]\nfrom='5:00'\nto='1:00'\nmode='balanced'\ndays=[[]]", "value"),
])
def test_bad_files(text, kind):
    assert refused(text) == kind


def test_random_damage_is_never_worse_than_a_refusal():
    good, chance = dump(profiles.of_settings("x", FULL)).encode(), random.Random(5)
    for _round in range(1500):
        data = bytearray(good)
        for _hit in range(chance.randint(1, 4)):
            place = chance.randrange(len(data))
            data[place:place + chance.randint(0, 9)] = bytes(
                chance.choices(b'[]{}="\n01x.', k=chance.randint(0, 5)))
        try:
            validate(parse(bytes(data)).values)
        except ProfileError:
            pass


def test_names_from_outside_are_cleaned():
    found = parse('[profile]\nformat=1\nname="a\\u0007b\\n<b>c"\n[guard]\nenabled=true'.encode())
    assert found.name == "a b <b>c"
    assert profiles.file_name("../../etc/pass:wd\0") == "etc pass wd"
    assert profiles.file_name("...") == "profile"


CONF = """
[charger]
governor = performance
energy_performance_preference = performance
scaling_max_freq = 3000000
turbo = auto  # by load
[battery]
governor = powersave
energy_performance_preference = balance_power
platform_profile = quiet
enable_thresholds = true
start_threshold = 60
stop_threshold = 80
turbo = never
"""


def test_a_file_of_auto_cpufreq():
    found = parse(CONF.encode(), "auto-cpufreq")
    assert found.foreign_format and found.name == "auto-cpufreq"
    assert found.values == {
        "mode": "auto", "ac_profile": "performance", "battery_profile": "power-saver",
        "turbo": "auto", "method": "watch", "charge_limit": 80, "platform": "auto"}
    assert found.ignored == [] and found.khz == {"charger": 3_000_000}
    assert found.handled == [("battery.start_threshold", "automatic")]
    assert parse(b"[charger]\nturbo = never\n[battery]\nturbo = never\n").values == {
        "turbo": "off"}
    odd = parse(b"[battery]\ngovernor=powersave\nstop_threshold=5\nenable_thresholds=true\n"
                b"scaling_max_freq=fast\nturbo=maybe\nplatform_profile=../x\n")
    assert odd.ignored == ["battery.platform_profile", "battery.scaling_max_freq",
                           "battery.stop_threshold", "battery.turbo"]
    assert odd.values == {"mode": "auto", "battery_profile": "balanced"} and not odd.khz
    assert refused("[battery]\ngovernor = magic\n") == "empty"


def test_every_line_of_the_original_has_an_answer():
    """All settings that its example file offers."""
    both = """governor = powersave
energy_performance_preference = balance_performance
hwp_dynamic_boost = true
energy_perf_bias = 6
platform_profile = quiet
enforce_platform_profile = true
scaling_min_freq = 800000
scaling_max_freq = 2000000
turbo = auto
"""
    found = parse(f"""[charger]
{both}
[power_supply_ignore_list]
name1 = mouse
[battery]
battery_device = BAT1
{both}
enable_thresholds = true
start_threshold = 0
stop_threshold = 100
""".encode())
    assert not found.ignored
    assert found.values["platform"] == "quiet" and found.values["quick"] is True
    assert found.values["charge_limit"] == 0
    assert {line.split(".")[-1] for line, _why in found.handled} == {
        "battery_device", "start_threshold", "scaling_min_freq", "enforce_platform_profile",
        "energy_perf_bias", "hwp_dynamic_boost", "power_supply_ignore_list"}
    from acfm.ui import profile_words
    for reason in {*profiles.HANDLED.values(), "no-limits"}:
        assert profile_words.handled(reason)


@pytest.mark.parametrize("bias, mode", [("0", "performance"), ("4", "balanced"),
                                        ("15", "power-saver"), ("power", "power-saver")])
def test_the_older_energy_setting(bias, mode):
    found = parse(f"[charger]\nturbo=auto\nenergy_perf_bias={bias}".encode())
    assert found.values["ac_profile"] == mode and not found.handled


@pytest.mark.parametrize("mains, battery, wanted, kept", [
    (3_000_000, 2_000_000, (75, 50), {"max_percent": 3_000_000, "battery_percent": 2_000_000}),
    (3_000_000, 3_000_000, (75, 0), {"max_percent": 3_000_000}),
    (None, 2_000_000, (100, 50), {"battery_percent": 2_000_000}),
    (3_000_000, None, (75, 100), {"max_percent": 3_000_000}),
    (9_000_000, 400_000, (100, 20), {"max_percent": 9_000_000, "battery_percent": 400_000})])
def test_frequencies_become_a_share_of_this_processor(mains, battery, wanted, kept):
    text = "".join(f"[{name}]\nscaling_max_freq = {khz}\n" for name, khz in (
        ("charger", mains), ("battery", battery)) if khz)
    found = profiles.adapt(parse(text.encode()), {"max_khz": 4_000_000, "control": "x"})
    assert (found.values["max_percent"], found.values["battery_percent"]) == wanted
    assert found.from_khz == kept and not found.khz
    again = profiles.adapt(found, {"max_khz": 1})  # Only once.
    assert again.values["max_percent"] == wanted[0]
    assert parse(dump(found).encode()).values == found.values
    changed = compare(DEFAULTS, found, {**LAPTOP, "laptop": True})
    assert {c.key: c.khz for c in changed if c.khz} == kept


def test_without_a_frequency_driver_the_line_is_explained():
    found = profiles.adapt(parse(b"[charger]\nscaling_max_freq = 3000000\nturbo = auto"),
                           {"max_khz": None, "control": "none"})
    assert found.handled == [("charger.scaling_max_freq", "no-limits")]
    assert "max_percent" not in found.values


def test_a_very_low_limit_is_pointed_out():
    risky = lambda now, new, key="max_percent": compare(
        {**DEFAULTS, key: now}, parse((HEAD + f"[speed]\nhighest_percent"
                                       f"{'_on_battery' if key != 'max_percent' else ''}={new}"
                                       ).encode()), {**LAPTOP, "laptop": True})[0].risk
    assert risky(100, 40) == "slow" and risky(100, 60) == "" and risky(30, 40) == ""
    assert risky(0, 40, "battery_percent") == "slow" and risky(40, 0, "battery_percent") == ""


def test_the_comparison():
    profile = parse((HEAD + """
[speed]
turbo = "off"
highest_percent = 100
maker_mode = "max-power"
[guard]
enabled = false
limit = 100
[battery]
charge_limit = 80
""").encode())
    state = lambda found: {c.key: (c.state, c.reason, c.risk) for c in found}
    assert state(compare(DEFAULTS, profile, LAPTOP)) == {
        "turbo": ("change", "", ""), "max_percent": ("same", "", ""),
        "platform": ("skip", "no-maker-mode", ""), "guard": ("change", "", "guard-off"),
        "guard_limit": ("skip", "above-critical", ""), "charge_limit": ("change", "", "")}
    bare = compare(DEFAULTS, profile, {})
    assert state(bare)["turbo"][:2] == ("skip", "no-turbo")
    assert state(bare)["charge_limit"][:2] == ("skip", "no-charge-limit")
    assert profiles.changes(bare) == {"guard": False, "guard_limit": 100}
    later = compare(DEFAULTS, parse((HEAD + "[guard]\nlimit=95").encode()), LAPTOP,
                    {"guard": {"limit": 90}})
    assert later[0].risk == "guard-later"
    assert profiles.after(DEFAULTS, later)["guard_limit"] == 95


def test_the_ready_made_leave_the_guard_alone():
    for values in profiles.ready_made().values():
        assert validate(values) == values and not {"guard", "guard_limit"} & values.keys()


def test_the_list_knows_whose_a_profile_is(tmp_path):
    library = Library(tmp_path / "list", clock=lambda: 5)
    assert library.entries() == [] and library.previous() is None
    own = library.add(profiles.of_settings("Mine", FULL), own=True)
    assert own.origin == "own" and own.accepted
    other = library.add(profiles.of_settings("Mine", DEFAULTS), own=False)
    assert other.path != own.path and other.origin == "foreign" and not other.accepted
    assert library.add(profiles.of_settings("Mine", DEFAULTS), own=False).path == other.path
    library.accept(other)
    find = lambda path: next(e for e in library.entries() if e.path == path)
    assert find(other.path).accepted
    # Changed by somebody afterwards: the consent was for another content.
    for path in (other.path, own.path):
        path.write_text(path.read_text().replace("enabled = true", "enabled = false"))
        assert not find(path).accepted
    assert find(own.path).origin == "changed"
    (tmp_path / "list/broken.acfm").write_text("x")
    (tmp_path / "list/placed.acfm").write_text(HEAD + "[guard]\nenabled = true")
    assert {e.path.name: e.origin for e in library.entries()} == {
        "Mine.acfm": "changed", "Mine 2.acfm": "foreign", "placed.acfm": "foreign"}
    library.index_path.write_text("[1, 2")
    assert all(not e.accepted for e in library.entries())
    library.remove(own)
    assert not own.path.exists()
    library.keep_previous(FULL)
    assert library.previous().values["charge_limit"] == 80


def test_every_setting_has_words():
    from acfm.ui import profile_words
    for key in profiles.PORTABLE:
        assert profile_words.title(key) and profile_words.explain(key)
        assert profile_words.value(key, FULL[key]) and profile_words.value(key, DEFAULTS[key])
    for name in profiles.PARTS:
        assert profile_words.part(name)
    for name in profiles.ready_made():
        assert all(profile_words.ready_made(name))
    source = (ROOT / "acfm/core/profiles.py").read_text()
    for reason in ("no-battery", "no-charge-limit", "no-turbo", "no-maker-mode", "above-critical"):
        assert reason in source and profile_words.skipped(reason)
    for risk in ("slow", "guard-off", "guard-later", "no-warning"):
        assert risk in source and profile_words.risk(risk)
    for kind in ("large", "text", "unknown", "newer", "empty", "value"):
        assert profile_words.error(ProfileError(kind, "d"))


def test_the_rings():
    from acfm.core.schedule import day_runs
    assert day_runs({**DEFAULTS, "mode": "performance"}, True) == [(0, 1440, "performance")]
    assert day_runs({**DEFAULTS, "schedule": [NIGHT]}, True, 0) == [
        (0, 420, "power-saver"), (420, 1320, "balanced"), (1320, 1440, "power-saver")]


COMMANDS = '''
"$PY" "$ROOT/tests/fake_daemon.py" --test-root "$M" & D=$!
sleep 1
run() {{ echo "== $*"; "$PY" -c "import sys; from acfm.app import main; sys.exit(main())" "$@"; echo "code $?"; }}
run --export "$T/mine.acfm"
run --show "$T/other.acfm"
echo yes | run --import "$T/other.acfm"
run --import "$T/other.acfm" --accept-risk
run --import "$T/other.acfm"
run --import "$T/mine.acfm" --accept-risk
run --show "$T/none.acfm"
kill $D
'''


def test_in_the_terminal(tmp_path):
    from machines import MACHINES, build
    machine = tmp_path / "machine"
    build(machine, **MACHINES["intel-hwp-laptop"])
    (tmp_path / "other.acfm").write_text(HEAD + "[speed]\nturbo='off'\nhighest_percent=70\n")
    import os
    run = subprocess.run(
        ["dbus-run-session", "--", "sh", "-c", COMMANDS.format()], text=True, timeout=60,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={
            **os.environ, "PY": sys.executable, "ROOT": str(ROOT), "M": str(machine),
            "T": str(tmp_path), "ACFM_BUS": "session", "LC_ALL": "C.UTF-8", "LANGUAGE": "en",
            "XDG_CONFIG_HOME": str(tmp_path / "config"), "PYTHONPATH": str(ROOT),
            "PYTHONDONTWRITEBYTECODE": "1"})
    text = run.stdout
    steps = text.split("== ")[1:]
    assert "Traceback" not in text, text
    assert tomllib.loads((tmp_path / "mine.acfm").read_text())["speed"]["turbo"] == "auto"
    assert "What changes: 2" in steps[1] and "By mode  →  Always off" in steps[1], text
    # A pipe is no consent.
    assert "Nothing was changed" in steps[2] and "code 1" in steps[2]
    assert "Done." in steps[3] and "code 0" in steps[3]
    assert "in force already" in steps[4]
    assert "What changes: 2" in steps[5] and "Done." in steps[5]
    assert "code 1" in steps[6]
    kept = sorted((tmp_path / "config/auto-cpufreq-mod").glob("before-*.acfm"))
    assert {parse(path.read_bytes()).values["turbo"] for path in kept} == {"auto", "off"}
