"""The long memory, the programs, the schedule and the warnings."""
import stat
import time

import pytest

from acfm.core.alerts import Alerts
from acfm.core.engine import Engine, decide, planned
from acfm.core.journal import Journal
from acfm.core.programs import Programs, program_of
from acfm.core.settings import DEFAULTS, InvalidSetting, SettingsStore, validate
from machines import MACHINES, FakeMsr, KernelSysfs, build, put
from test_engine import Clock

NOON = 1_800_000_000 // 86400 * 86400 + 43200


def sample(load=10, khz=2_000_000, watts=10.0, on_ac=False, percent=60, heat=50, power=6.0,
           fan=None):
    return {"temperature": heat, "power": power, "load": load, "core_khz": {"0": khz},
            "on_ac": on_ac, "fan": fan, "batteries": [{
                "name": "BAT0", "model": "TEST", "status": "Full" if on_ac else "Discharging",
                "watts": watts, "percent": percent, "energy_full": 47.0,
                "energy_design": 53.0, "cycles": 212}]}


class Log:
    def __init__(self, path):
        self.now = NOON
        self.journal = Journal(path / "history.db", lambda: self.now)

    def run(self, minutes, profile="power-saver", **values):
        for _i in range(minutes * 12):
            self.journal.add(sample(**values), profile, 4_000_000)
            self.now += 5


def test_five_minutes_become_a_row_and_survive_a_restart(tmp_path):
    log = Log(tmp_path)
    log.run(12, watts=9.0)
    log.run(12, watts=12.0, on_ac=True, percent=80, heat=70)
    log.journal.close()
    assert stat.S_IMODE((tmp_path / "history.db").stat().st_mode) == 0o600
    again = Journal(tmp_path / "history.db", lambda: log.now)
    rows = again.rows("day")
    assert [r["start"] for r in rows] == [NOON + 300 * i for i in range(5)]
    assert rows[0]["draw"] == pytest.approx(9) and rows[0]["profile"] == "power-saver"
    assert rows[-1]["draw"] is None and rows[-1]["away"] == 0 and rows[-1]["hottest"] == 70
    assert len(again.rows("week")) == 1
    hour = again.rows("week")[0]
    assert hour["temperature"] == pytest.approx(60, abs=0.3)
    assert hour["draw"] == pytest.approx(9)
    assert again.wear() == [{"battery": "BAT0 TEST", "month": time.strftime(
        "%Y-%m", time.gmtime(NOON)), "full": 47.0, "cycles": 212,
        "health": pytest.approx(88.68, abs=0.01)}]


def test_sleep_does_not_count(tmp_path):
    log = Log(tmp_path)
    log.run(5)
    log.now += 3 * 3600
    log.run(5)
    assert log.journal.modes(1)["power-saver"]["seconds"] == pytest.approx(300, abs=10)


def test_old_rows_go_and_a_damaged_file_is_replaced(tmp_path):
    log = Log(tmp_path)
    log.run(6)
    log.now += 40 * 86400
    log.run(6)
    log.journal._close()
    assert min(r[0] for r in log.journal._ask("select start from rows")) > NOON + 86400
    log.journal.close()
    (tmp_path / "history.db").write_bytes(b"no database at all" * 100)
    assert Journal(tmp_path / "history.db", lambda: log.now).rows("month") == []


def test_what_the_saving_mode_brought(tmp_path):
    log = Log(tmp_path)
    log.run(30, "power-saver", load=20, khz=2_000_000, watts=8.0)
    log.run(5, on_ac=True)
    assert log.journal.gain(1) == {
        "used": pytest.approx(1800, abs=10), "other": 0, "seconds": None}
    # Half the load at twice the speed is the same work.
    log.run(30, "balanced-battery", load=10, khz=4_000_000, watts=10.0)
    log.run(5, on_ac=True)
    assert log.journal.gain(1)["seconds"] == pytest.approx(1800 * 0.2, rel=0.02)
    assert log.journal.modes(1)["balanced"]["watts"] == pytest.approx(10)


def test_different_work_is_not_compared(tmp_path):
    log = Log(tmp_path)
    log.run(30, "power-saver", load=2, watts=5.0)
    log.run(30, "balanced-battery", load=90, khz=4_000_000, watts=30.0)
    log.run(5, on_ac=True)
    assert log.journal.gain(1)["seconds"] is None


@pytest.mark.parametrize("unit, name", [
    ("app-gnome-google\\x2dchrome-4242.scope", "google-chrome"),
    ("app-org.gnome.Terminal.slice", "org.gnome.Terminal"),
    ("dbus-:1.2-org.gnome.Nautilus@0.service", "org.gnome.Nautilus"),
    ("app-dbus\\x2d:1.2\\x2dorg.gnome.Calendar@1.service", "org.gnome.Calendar"),
    ("app-flatpak-org.telegram.desktop-1234.scope", "org.telegram.desktop"),
    ("snap.firefox.firefox-0a1b2c3d-1111-2222-3333-444455556666.scope", "firefox_firefox"),
    ("app-org.gnome.Evolution\\x2dalarm\\x2dnotify@autostart.service",
     "org.gnome.Evolution-alarm-notify"),
    ("org.gnome.Shell@wayland.service", "org.gnome.Shell"),
    ("ptyxis-spawn-0a1b2c3d-1111-2222-3333-444455556666.scope", "terminal"),
    ("NetworkManager.service", "NetworkManager"), ("session-2.scope", "session"),
    ("docker-" + "ab" * 32 + ".scope", "docker")])
def test_names_of_programs(unit, name):
    assert program_of(unit) == name


APPS = "sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service/app.slice"


def test_watts_are_shared_out(tmp_path):
    clock, fs = Clock(), KernelSysfs(tmp_path)
    programs = Programs(fs, clock)
    busy = [0]

    def step(chrome, editor, system, power, load):
        busy[0] += chrome + editor + system + 100_000
        put(tmp_path, "proc/stat", f"cpu {busy[0] // 10_000} 0 0 1000 0 0 0 0")
        for name, extra in (("app-gnome-google\\x2dchrome-1.scope", chrome / 2),
                            ("app-gnome-google\\x2dchrome-2.scope", chrome / 2),
                            ("app-gnome-code-3.scope", editor)):
            path = tmp_path / APPS / name / "cpu.stat"
            old = int(path.read_text().split()[1]) if path.exists() else 0
            put(tmp_path, f"{APPS}/{name}/cpu.stat", f"usage_usec {old + int(extra)}\nx 1")
        clock.now += 10
        programs.update(sample(load=load, power=power), 12.0)

    step(0, 0, 0, 3.0, 0)
    step(0, 0, 0, 3.0, 0)
    step(3_000_000, 1_000_000, 900_000, 8.0, 40)
    found = programs.read()
    chrome, code = (next(p for p in found["programs"] if p["name"] == n)
                    for n in ("google-chrome", "code"))
    assert found["rest"] == pytest.approx(3) and found["package"] == pytest.approx(8)
    assert chrome["watts"] == pytest.approx(3.0) and code["watts"] == pytest.approx(1.0)
    assert sum(p["watts"] for p in found["programs"]) == pytest.approx(5)
    assert chrome["wh"] == pytest.approx(3 * 10 / 3600) and programs.top() == "google-chrome"
    programs.update(sample(on_ac=True), None)
    assert programs.read()["programs"] == []


RULE = {"on": True, "from": 22 * 60, "to": 7 * 60, "days": [4], "profile": "power-saver",
        "mains": False}


@pytest.mark.parametrize("when, fits", [
    ("2026-12-25 23:00", True), ("2026-12-26 06:59", True), ("2026-12-26 07:00", False),
    ("2026-12-25 06:00", False), ("2026-12-26 23:00", False), ("2026-12-25 21:59", False)])
def test_schedule_over_midnight(when, fits):  # 25 December 2026 is a Friday.
    moment = time.strptime(when, "%Y-%m-%d %H:%M")
    assert (planned([RULE], True, moment) is not None) == fits


def test_schedule_and_the_other_rules():
    friday = time.strptime("2026-12-25 23:00", "%Y-%m-%d %H:%M")
    settings = {**DEFAULTS, "schedule": [RULE], "app_rules": True}
    said = lambda on_ac=True, app=False, **more: (lambda d: (d.profile, d.reason))(
        decide({**settings, **more}, on_ac, app, moment=friday))
    assert said() == ("power-saver", "schedule")
    assert said(app=True) == ("performance", "app")
    assert said(mode="balanced")[1] == "manual"
    assert said(schedule=[{**RULE, "on": False}])[1] == "ac"
    assert said(on_ac=False, schedule=[{**RULE, "mains": True}])[1] == "battery"


@pytest.mark.parametrize("bad", [
    {}, [{}], [{**RULE, "from": 1440}], [{**RULE, "days": [7]}], [{**RULE, "profile": "auto"}],
    [{**RULE, "on": 1}], [{**RULE, "more": 1}], [RULE] * 13])
def test_bad_schedules(bad):
    with pytest.raises(InvalidSetting):
        validate({"schedule": bad})


def test_warnings():
    with pytest.raises(InvalidSetting):
        validate({"alerts": {"other": True}})
    assert validate({"alerts": {"fan": False}})["alerts"] == {
        "hot": True, "fan": False, "drain": True}
    alerts, now = Alerts(), [0]

    def go(seconds, wanted=DEFAULTS["alerts"], draw=10, **values):
        last = None
        for _i in range(seconds // 2):
            now[0] += 2
            last = alerts.update(sample(**values), 100, 10, draw, wanted, now[0], now[0], "x")
        return last

    assert go(60, heat=80, fan=2000) is None
    first = go(20, heat=98, fan=2000)
    assert first["kind"] == "hot" and go(60, heat=95, fan=2000) is first  # Told once.
    go(20, heat=60, fan=2000)
    assert go(60, heat=99, fan=2000) is first  # Not again within a quarter of an hour.
    assert go(60, heat=80, fan=0)["kind"] == "fan"
    assert go(200, draw=25)["kind"] == "fan"
    drain = go(200, draw=25)
    assert drain["kind"] == "drain" and drain["program"] == "x" and drain["value"] == 25


def test_a_resting_or_missing_fan_is_no_alarm():
    for turns, heat in ((0, 95), (None, 95)):
        alerts = Alerts()
        assert not any(alerts.update(sample(heat=heat, fan=turns), 100, None, None,
                                     DEFAULTS["alerts"], t, t) for t in range(0, 300, 2))


def test_the_engine_remembers(tmp_path):
    build(tmp_path, **MACHINES["intel-hwp-laptop"])
    fs, clock, wall = KernelSysfs(tmp_path), Clock(), [NOON]
    engine = Engine(SettingsStore(tmp_path / "s.json"), fs, clock, FakeMsr(fs),
                    wall=lambda: wall[0])
    for _i in range(200):
        clock.now += 2
        wall[0] += 2
        snapshot = engine.tick()
    assert snapshot["alert"] is None
    found = engine.journal.read("day")
    assert len(found["rows"]) == 2 and found["rows"][0]["draw"] == pytest.approx(11.4)
    assert found["wear"][0]["health"] == pytest.approx(88.68, abs=0.01)
    engine.close()
