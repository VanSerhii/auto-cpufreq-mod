"""The real window talking to the real service over a private D-Bus."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from acfm.hw.cpu import clean_model
from machines import MACHINES, build, past, programs, put

ROOT = Path(__file__).parent.parent
STEPS = '''
import json, os, sys, traceback
sys.path.insert(0, {root!r})
from acfm.app import Application
from gi.repository import GLib

app = Application()
settings = {settings!r}

def saved(key):
    return json.load(open(settings))[key]

def steps():
    window = app.window
    pages = window.pages
    yield lambda: window.states.get_visible_child_name() == "ready"
    for name in pages:
        window.stack.set_visible_child_name(name)
        yield lambda: True
    if {controllable!r}:
        for mode in ("performance", "power-saver", "auto"):
            pages["overview"].modes[mode].set_active(True)
            yield lambda: saved("mode") == mode
        pages["processor"].maximum.set_value(60)
        yield lambda: saved("max_percent") == 60
        pages["processor"].on_battery.set_enable_expansion(True)
        pages["processor"].battery_maximum.set_value(45)
        yield lambda: saved("battery_percent") == 45
        pages["processor"].on_battery.set_enable_expansion(False)
        yield lambda: saved("battery_percent") == 0
    pages["automation"].guard.set_active(False)
    yield lambda: saved("guard") is False
    pages["automation"].guard.set_active(True)
    yield lambda: saved("guard") is True
    pages["automation"].custom.set_enable_expansion(True)
    pages["automation"].limit.set_value(77)
    yield lambda: saved("guard_limit") == 77
    pages["automation"].new_app.set_text("obs")
    pages["automation"].new_app.emit("apply")
    yield lambda: "obs" in saved("apps")
    plan = pages["automation"].schedule
    window.stack.set_visible_child_name("automation")
    plan._on_add(None)
    yield lambda: len(saved("schedule")) == 1 and len(plan.rows) == 1
    plan._on_add(None)
    yield lambda: len(saved("schedule")) == 2 and len(plan.rows) == 2
    assert plan.plan.runs
    plan.rows[0].set_enable_expansion(False)
    yield lambda: saved("schedule")[0]["on"] is False
    plan._on_remove(0)
    yield lambda: len(saved("schedule")) == 1 and saved("schedule")[0]["from"] == 540
    yield lambda: len(plan.rows) == 1
    plan._on_remove(0)
    yield lambda: saved("schedule") == [] and not plan.rows
    pages["automation"].alerts["hot"].set_active(False)
    yield lambda: saved("alerts") == {{"hot": False, "fan": True, "drain": True}}
    window.stack.set_visible_child_name("automation")
    section = pages["automation"].profiles
    from acfm.ui.profiles import SaveDialog
    from gi.repository import Gio
    from pathlib import Path
    keep = SaveDialog(section)
    keep.present(window)
    assert not keep.button.get_sensitive()
    keep.name.set_text("Mine <b>")
    assert keep.button.get_sensitive()
    keep.save()
    yield lambda: [c.entry.origin for c in section.cards] == ["own"] + 3 * ["ready"]
    yield lambda: "acfm-active" in section.cards[0].use.get_css_classes()
    folder = Path(settings).parent
    section.write(section.cards[0].entry, folder / "out.acfm")
    assert "Mine <b>" in (folder / "out.acfm").read_text()
    (folder / "bad.acfm").write_text("x")
    section.open_file(Gio.File.new_for_path(str(folder / "bad.acfm")))
    section.problem.force_close()
    lines = ['[profile]', 'format=1', 'name="Theirs"', 'note="a & <b"', '[guard]',
             'enabled=false', '[battery]', 'charge_limit=80', '[programs]',
             'names=["x & y", "<z"]', '[speed]', 'maker_mode="cool"', '["<>"]', 'k=1']
    (folder / "their.acfm").write_text(chr(10).join(lines))
    guard, listed = saved("guard"), saved("apps")
    window.open_profile(Gio.File.new_for_path(str(folder / "their.acfm")))
    yield lambda: getattr(section, "dialog", None)
    dialog = section.dialog
    assert dialog.foreign and not dialog.apply.get_sensitive()
    dialog._use()  # Not without the consent, whatever way it is called.
    assert saved("guard") is guard and saved("apps") == listed
    dialog.agree.set_active(True)
    assert dialog.apply.get_sensitive()
    yield lambda: True
    dialog.apply.emit("clicked")
    yield lambda: saved("guard") is False and saved("apps") == ["x & y", "<z"]
    yield lambda: section.settings["guard"] is False and section.back.get_visible()
    theirs = next(c for c in section.cards if c.entry.origin == "foreign")
    assert next(e for e in section.library.entries() if e.origin == "foreign").accepted
    section.go_back()
    dialog = section.dialog
    assert dialog.agree is None and dialog.apply.get_sensitive()
    dialog.apply.emit("clicked")
    yield lambda: saved("guard") is guard and saved("apps") == listed
    yield lambda: section.settings["guard"] is guard
    section.library.remove(theirs.entry)
    section.reload()
    assert len(section.cards) == 4
    tools = pages["tools"]
    assert {model!r} in tools.report()
    if {hot!r}:
        window.stack.set_visible_child_name("tools")
        tools.stop_at.set_value(60)
        tools.start_stress(60)
        workers = [w.pid for w in tools.workers]
        assert len(workers) == tools.facts["threads"]
        yield lambda: "45" in tools.dial.lines[0] and tools.dial.lines[2]
        with open({hot!r}, "w") as sensor:
            sensor.write("75000")
        yield lambda: not tools.running
        assert "75" in tools.result.value.get_label()
        assert not any(os.path.exists(f"/proc/{{pid}}") for pid in workers)
        yield lambda: any(r.get_visible() for r in tools.process_rows)
    import acfm.ui.control as control_module
    control = pages["control"]
    if {unlocked!r}:
        control_module.SECONDS, control_module.SETTLE_SECONDS = 2, 0
        control.cards["watch"].set_active(True)
        yield lambda: saved("method") == "watch"
        yield lambda: control.settings["method"] == "watch"
        control._compare()
        yield lambda: control.timer is None
        assert set(control.results) == {{"kernel", "watch"}} and control.verdict.get_label()
        yield lambda: saved("method") == "watch"
        control._compare()
        control.stop("x")
        assert control.verdict.get_label() == "x" and not control.workers
    power = pages["power"]
    window.stack.set_visible_child_name("power")
    yield lambda: power.chip.rows["model"].value.get_label() and power.chip.details
    assert power.chip.scene.facts and power.chip.apart.get_active()
    power.chip.apart.set_active(False)
    power.choose("fan")
    power.choose("sensors")
    sensors = power.sensors
    yield lambda: sensors.parts and sensors.lanes.groups
    sensors.map.choose(list(sensors.parts)[0])
    assert len(sensors.lanes.groups) == 1
    sensors.map.choose(None)
    assert len(sensors.lanes.groups) == len(sensors.parts)
    power.choose("programs")
    import machines
    amount = iter(range(200, 100000, 5))
    machines.programs(os.path.dirname(settings), next(amount))
    def seen():
        machines.programs(os.path.dirname(settings), next(amount))
        rows = power.programs.rows  # The first moment may belong to Linux alone.
        return rows and rows[0].get_title() == "google-chrome"
    yield seen
    assert power.programs.rows[0].get_title() == "google-chrome"
    power.choose("past")
    for name in ("week", "month", "day"):
        power.past.buttons[name].set_active(True)
        yield lambda: power.past.chart.data and power.past.chart.data["range"] == name
        assert power.past.chart.data["rows"] and power.past.wear.points
    assert power.past.verdict.get_label()
    power.past.client.clear_journal(lambda _v: power.past.ask(True))
    yield lambda: not power.past.wear_box.get_visible()
    window._on_alert(None, {{"id": 1, "kind": "drain", "value": 25, "usual": 9,
                            "program": "firefox"}})
    yield lambda: getattr(window, "last_warning", "")
    power.choose("battery")
    section = power.battery.batteries[0]
    yield lambda: section.get_visible() and section.facts["percent"].value.get_label()
    assert not power.battery.batteries[1].get_visible()
    section.look.set_selected(2)
    assert window.prefs["battery_look"] == "removable" and not section.pack.built_in
    section.look.set_selected(0)
    if {charge!r}:
        yield lambda: power.fan.maker is not None and power.fan.cooling.get_visible()
        power.fan.maker.set_selected(4)
        yield lambda: saved("platform") == "performance"
        yield lambda: power.fan.settings["platform"] == "performance"
        power.fan.maker.set_selected(0)
        yield lambda: saved("platform") == "auto"
        yield lambda: power.battery.care.get_visible() and power.battery.level.get_visible()
        power.battery.stop_early.set_active(True)
        yield lambda: saved("charge_limit") == 80 and power.battery.limit == 80
        power.battery.scale.set_value(60)
        yield lambda: saved("charge_limit") == 60 and power.battery.limit == 60
        power.battery.stop_early.set_active(False)
        yield lambda: saved("charge_limit") == 0
    import acfm.ui.expert as module
    module.STEP_SECONDS = module.FINAL_SECONDS = 3
    module.WARM_SECONDS = 0
    expert = pages["expert"]
    window.stack.set_visible_child_name("expert")
    assert expert.gate.get_visible() and not expert.body.get_visible()
    expert._ask_consent(None)
    dialog = window.get_visible_dialog()
    assert not dialog.get_response_enabled("accept")
    expert.agree.set_active(True)
    assert dialog.get_response_enabled("accept")
    dialog.emit("response", "accept")
    dialog.force_close()
    yield lambda: saved("expert") is True and expert.body.get_visible()
    if {controllable!r}:
        kind, picker = next(iter(expert.pickers.items()))
        picker.move(-1)
        expert.keep.set_active(True)
        yield lambda: saved("fixed").get(kind) == picker.chosen
        yield lambda: window.client.settings["fixed"].get(kind) == picker.chosen
        picker.move(-1)
        yield lambda: saved("fixed").get(kind) == picker.chosen
        expert.keep.set_active(False)
        yield lambda: saved("fixed") == {{}}
    if {unlocked!r}:
        yield lambda: expert.offer["volts"] == 125 and expert.cool_button.get_visible()
        expert._on_auto(None)
        yield lambda: expert.test and expert.test.workers
        yield lambda: expert.tuner is None
        assert expert.verdict.get_visible() and saved("overclock") == {{}}
        expert.sliders["steps"].scale.set_value(2)
        expert.sliders["pl1"].scale.set_value(130)
        assert expert.sliders["pl2"].scale.get_value() == 130
        for answer, kept in (("back", {{}}), ("keep", {{"pl1": 130, "pl2": 130, "steps": 2, "uv": 0}})):
            expert.sliders["steps"].scale.set_value(2)
            expert.sliders["pl1"].scale.set_value(130)
            expert._on_try(None)
            yield lambda: expert.question
            question = expert.question
            question.emit("response", answer)
            question.force_close()
            yield lambda: saved("overclock") == kept
            yield lambda: not expert.snapshot["expert"]["trial_left"]
            yield lambda: expert.settings["overclock"] == kept
        module.CoolTuner.LAST = 40
        expert._on_cool(None)
        yield lambda: expert.question
        expert.question.emit("response", "keep")
        kept = {{**kept, "uv": 20}}
        yield lambda: saved("overclock") == kept
        yield lambda: not expert.snapshot["expert"]["trial_left"]
        expert._on_try(None)
        yield lambda: expert.test and expert.test.workers
        pids = [w.pid for w in expert.test.workers]
        expert.stop()
        assert not any(os.path.exists(f"/proc/{{pid}}") for pid in pids)
        yield lambda: not expert.snapshot["expert"]["trial_left"]
        assert saved("overclock") == kept
    import acfm.ui.settings as options
    from acfm.ui.profile_words import value as words
    real, options.has_widget = options.has_widget, lambda: True
    window._show_preferences()
    dialog = window.get_visible_dialog()
    names = lambda: [r for r in dialog.names if getattr(r, "topic", None)]
    assert [r.topic for r in names()] == ["look", "readings", "widget", "computer", "updates"]
    for row in names():
        dialog._on_row(None, row)
        yield lambda: True
        assert dialog.stack.get_visible_child_name() == row.topic
    row, shown = dialog.ways["guard"]
    yield lambda: shown.get_label() == words("guard", saved("guard"))
    assert dialog.ways["charge_limit"][0].get_visible() == bool(window.facts["charge"])
    dialog.search.set_text("qqq")
    yield lambda: not names()
    dialog.search.set_text("highest FREQUENCY")
    yield lambda: names() and all(r.target for r in names())
    dialog._on_row(None, names()[0])
    dialog.ways["guard"][0].emit("activated")
    yield lambda: window.get_visible_dialog() is not dialog
    assert window.stack.get_visible_child_name() == "automation"
    options.has_widget = real
    window._show_about()
    window.get_visible_dialog().force_close()
    from acfm.ui.help import HelpDialog, topics
    guide = HelpDialog(window)
    guide.present(window)
    for topic in topics():
        guide.open(topic)
        yield lambda: True
        yield lambda: True
        assert guide.views.get_visible_page().get_title() == topic[0]
        guide.views.pop()
    guide.force_close()
    from acfm.ui.report import ReportDialog, content
    dialog = ReportDialog(window)
    dialog.present(window)
    assert {model!r} in content(dialog.text)
    dialog.force_close()
    for palette in ("aurora", "ruby", "emerald", "amber", "system"):
        window.palettes.set_palette(palette)
    before = len(pages["overview"].timeline.rows)
    pages["overview"].timeline.merge(list(pages["overview"].timeline.rows))
    assert len(pages["overview"].timeline.rows) == before > 0
    window.palettes.set_opacity(5)
    assert window.palettes.opacity == 40
    window.set_default_size(400, 600)
    yield lambda: True
    for language, word in (("de", "Sprache"), ("en", "Language"), ("system", "Language")):
        app.set_language(language)
        assert app.window is not window
        window = app.window
        from acfm.ui.window import _
        assert _("Language") == word
        yield lambda: window.states.get_visible_child_name() == "ready"
        yield lambda: window.pages["overview"].timeline.rows
    assert len(app.get_windows()) == 1

def drive():
    try:
        if drive.check is None or drive.check():
            drive.check, drive.tries = next(drive.steps), 0
        else:
            drive.tries += 1
    except StopIteration:
        print("ALL STEPS DONE")
        app.quit()
        return False
    except (OSError, KeyError, ValueError):
        drive.tries += 1
    except Exception:
        traceback.print_exc()
        app.quit()
        return False
    if drive.tries > 300:
        print("STUCK after", drive.check.__code__.co_firstlineno)
        app.quit()
        return False
    return True

def begin(_app):
    drive.steps, drive.check, drive.tries = steps(), None, 0
    GLib.timeout_add(100, drive)

app.connect_after("activate", begin)
app.run([])
'''

FULL = '''
def steps():
    window = app.window
    fan = window.pages["power"].fan
    yield lambda: window.states.get_visible_child_name() == "ready"
    yield lambda: fan.settings and fan.full_group.get_visible()
    assert not fan.full.get_active()
    fan.full.set_active(True)
    yield lambda: os.path.exists(settings) and saved("fan_full")
    fan.full.set_active(False)
    yield lambda: not saved("fan_full")

'''

BOARD = '''
def steps():
    window = app.window
    fan, found = window.pages["power"].fan, window.pages["power"].sensors
    yield lambda: window.states.get_visible_child_name() == "ready"
    window.stack.set_visible_child_name("power")
    window.pages["power"].choose("fan")
    yield lambda: fan.more_group.get_visible()
    fan.more.button.emit("clicked")
    yield lambda: fan.fan.facts and found.settings and found.board_group.get_visible()
    assert fan.fan.facts["board_search"] and not fan.fan.facts["has_fan"]
    assert found.look.get_visible() and not found.board.get_visible()
    found.look.button.emit("clicked")
    yield lambda: found.question.get_mapped()
    found.question.emit("response", "find")
    found.question.force_close()
    yield lambda: found.picture.get_visible() and found.picture.search["running"]
    yield lambda: os.path.exists(settings) and saved("board_drivers") == ["it87"]
    yield lambda: fan.fan.facts["has_fan"] and fan.fans.get_visible()
    yield lambda: found.settings["board_drivers"] == ["it87"] and not found.searching
    yield lambda: not fan.fan.facts["board_search"] and found.board.get_visible()
    assert not found.look.get_visible() and "it87" in found.board.get_subtitle()
    found.board.button.emit("clicked")
    yield lambda: saved("board_drivers") == []
    yield lambda: not found.board_group.get_visible()

'''


def talk(tmp_path, machine, script, locale_dir=""):
    """Runs the steps in a real window next to the real service."""
    env = {
        **os.environ, "ACFM_BUS": "session", "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "ACFM_LOCALE": locale_dir,
        "ACFM_ICONS": str(ROOT / "data/icons"), "GSK_RENDERER": "cairo",
        "GDK_BACKEND": "x11", "GSETTINGS_BACKEND": "memory", "GTK_A11Y": "none",
        "PYTHONDONTWRITEBYTECODE": "1", "NO_COLOR": "1", "LC_ALL": "C.UTF-8",
        "PYTHONPATH": f"{ROOT}:{ROOT}/tests", "ACFM_FAST": "1", "PY": sys.executable,
    }
    run = subprocess.run(
        ["xvfb-run", "-a", "dbus-run-session", "--", "sh", "-c",
         f'"$PY" "{ROOT}/tests/fake_daemon.py" --test-root "{machine}" & sleep 1; "$PY" "{script}"; kill $!'],
        env=env, cwd=tmp_path, capture_output=True, text=True, timeout=150)
    text = run.stdout + run.stderr
    assert "ALL STEPS DONE" in text, text
    # Rounding by one pixel inside libadwaita 1.9. The window is not affected.
    text = re.sub(r".*AdwClamp .* natural size must be >= min size\n", "", text)
    text = re.sub(r".*unable to send notifications .*\n", "", text)  # No desktop here.
    for bad in ("Traceback", "CRITICAL", "Gtk-WARNING", "Adwaita-WARNING", "GLib-GIO-WARNING"):
        assert bad not in text, text


needs_display = pytest.mark.skipif(
    not (shutil.which("xvfb-run") and shutil.which("dbus-run-session")),
    reason="needs xvfb-run and dbus-run-session")


@needs_display
@pytest.mark.parametrize("name", ["intel-hybrid", "intel-unlocked", "amd-zen4-epp", "intel-core2",
                                  "virtual-machine"])
def test_window(tmp_path, name):
    locale_dir = str(tmp_path / "locale")
    german = tmp_path / "locale/de/LC_MESSAGES"
    german.mkdir(parents=True)
    subprocess.run(["msgfmt", "-o", german / "auto-cpufreq-mod.mo", ROOT / "po/de.po"],
                   check=True)
    machine = tmp_path / "machine"
    build(machine, **{**MACHINES[name], "battery": "Discharging",
                      "charge": "percent", "ac": int(name == "intel-unlocked")})
    past(machine, 9)
    programs(machine, 100)
    script = tmp_path / "steps.py"
    script.write_text(STEPS.format(
        root=str(ROOT), settings=str(machine / "settings.json"),
        model=clean_model(MACHINES[name]["model"]),
        hot=str(machine / "sys/class/hwmon/hwmon1/temp1_input")
        if name != "virtual-machine" else "",
        charge=name == "amd-zen4-epp", unlocked=name == "intel-unlocked", controllable=name != "virtual-machine"))
    talk(tmp_path, machine, script, locale_dir)


@needs_display
def test_fan_at_full_speed(tmp_path):
    machine, script = tmp_path / "machine", tmp_path / "steps.py"
    build(machine, **MACHINES["intel-desktop"])
    put(machine, "sys/class/hwmon/hwmon4/name", "dell_smm")
    put(machine, "sys/class/hwmon/hwmon4/pwm1_enable", 2)
    script.write_text((STEPS[:STEPS.index("def steps():")] + FULL
                       + STEPS[STEPS.index("def drive():"):]).format(
        root=str(ROOT), settings=str(machine / "settings.json")))
    talk(tmp_path, machine, script)


def test_board_button(tmp_path):
    machine, script = tmp_path / "machine", tmp_path / "steps.py"
    build(machine, **{**MACHINES["intel-desktop"], "fan": None})
    script.write_text((STEPS[:STEPS.index("def steps():")] + BOARD
                       + STEPS[STEPS.index("def drive():"):]).format(
        root=str(ROOT), settings=str(machine / "settings.json")))
    talk(tmp_path, machine, script)


@pytest.mark.parametrize("low, high, least", [
    (0, 3.1, 4), (0, 24.1, 4), (38, 47, 16), (0, 3_300_000, 1_000_000), (50, 50, 16),
    (24, 101, 16), (0, 300, 4)])
def test_axis_is_round(low, high, least):
    script = f"""
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from acfm.ui.scenes import axis
print(*axis({low}, {high}, {least}))"""
    out = subprocess.run([sys.executable, "-c", script], cwd=ROOT, text=True,
                         capture_output=True, check=True).stdout.split()
    start, end, step = map(float, out)
    assert start <= low and end >= high and end - start >= least
    assert 1 <= (end - start) / step <= 4 and start % step == 0
