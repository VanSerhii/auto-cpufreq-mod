"""Help: every page explained on a live picture of it, drawn with example data."""
import math
from gettext import gettext as _

from gi.repository import Adw, GLib, Gtk

from ..core.profiles import Change
from ..core.settings import DEFAULTS
from ..core.tuner import Measured
from . import labels, prefs
from .art import Canvas, fade, heat, rgba, rounded
from .sensor_art import ComputerMap, split_parts
from .scenes import (CoolingPicture, FrequencyPicker, LimitStrips, Portrait, PowerFlow, RuleMap,
                     SpeedRuler, TestDial, Timeline, TuneChart, MethodPicture)
from .battery import BatteryPack
from .chip import ChipScene
from .desktop_art import DesktopLink, LowBattery, UpdateWay
from .profile_art import BeforeAfter, ChangePicture
from .settings_art import WidgetPicture
from .schedule import NIGHT, WORK, WeekPlan
from .usage import Streams

BADGE, BADGE_INK = rgba("#ffc21a"), rgba("#201a00")

FACTS = {"model": "Intel Core i5-7500T", "kinds": {}, "temp_critical": 80,
         "power_limit": 35.0, "power_scale": 35.0, "min_khz": 800_000, "max_khz": 3_300_000,
         "base_khz": 2_700_000}
SAMPLE = {"time": 180.0, "temperature": 51, "power": 18.4, "load": 57, "on_ac": True,
          "batteries": [], "held": ["cores"],
          "core_load": {"0": 34, "1": 88, "2": 62, "3": 45},
          "core_khz": {"0": 2_300_000, "1": 3_100_000, "2": 3_100_000, "3": 2_600_000}}
SNAPSHOT = {"sample": SAMPLE, "mode": "auto", "profile": "balanced", "reason": "ac",
            "app": "", "cpu": {"limit_khz": 3_300_000, "turbo": True},
            "guard": {"enabled": True, "active": False, "limit": 73, "max_percent": 100}}


def example_rows():
    rows = []
    for second in range(0, 181, 2):
        wave = 0.5 + 0.42 * math.sin(second / 17) + 0.06 * math.sin(second / 3)
        rows.append({"time": float(second), "load": 100 * wave, "power": 3 + 21 * wave,
                     "average_khz": 1_000_000 + 2_100_000 * wave,
                     "temperature": 38 + 17 * wave, "held": ["cores"] if wave > 0.6 else []})
    return rows


class Badges(Canvas):
    """Numbered marks over a picture."""

    __gtype_name__ = "AcfmBadges"

    def __init__(self, places, first):
        super().__init__(height=1, min_width=1)
        self.places, self.first = places, first
        self.set_can_target(False)
        self.set_accessible_role(Gtk.AccessibleRole.PRESENTATION)

    def draw(self, paint, width, height):
        for number, place in enumerate(self.places, self.first):
            x, y = place(width, height)
            draw_badge(paint, x, y, number)


def draw_badge(paint, x, y, number):
    paint.dot(x, y, 13, fade(BADGE_INK, 0.35))
    paint.dot(x, y, 11.5, BADGE)
    paint.text(str(number), x, y - 9 * paint.text_scale, 10, BADGE_INK, 700, 0.5)


class Badge(Canvas):
    __gtype_name__ = "AcfmBadge"

    def __init__(self, number):
        super().__init__(height=26, min_width=26, valign=Gtk.Align.START)
        self.number = number
        self.set_hexpand(False)
        self.set_size_request(26, 26)

    def do_measure(self, orientation, for_size):
        return 26, 26, -1, -1

    def draw(self, paint, width, height):
        draw_badge(paint, 13, 13, self.number)


class PanelPicture(Canvas):
    """The top bar with the widget and its menu, simplified."""

    __gtype_name__ = "AcfmPanelPicture"

    def __init__(self):
        super().__init__(height=230, min_width=300)

    def draw(self, paint, width, height):
        dark, white = rgba("#101012"), rgba("#ffffff")
        paint.fill(rounded(0, 0, width, 34, 10), dark)
        paint.dot(18, 17, 4, white)
        paint.text("20:59", width / 2 - 90, 8, 10.5, white, 600, 0.5)
        x = width / 2 + 10
        paint.fill(rounded(x - 12, 4, 178, 26, 13), rgba("#48484c"))
        for index, load in enumerate((0.4, 0.9, 0.65, 0.5)):
            paint.fill(rounded(x + index * 6, 26 - 18 * load, 4, 18 * load, 1.5),
                       heat(0.5 + 0.4 * load))
        paint.text("3.1 GHz  51 °C", x + 34, 8, 10.5, white, 600)
        left = x - 60
        paint.fill(rounded(left, 44, 260, height - 50, 16), rgba("#363639"))
        for index in range(4):
            load = (0.4, 0.9, 0.65, 0.5)[index]
            paint.fill(rounded(left + 18 + 38 * (index % 2), 60 + 38 * (index // 2), 35, 35,
                               5), heat(0.25 + 0.6 * load))
        for index, part in enumerate((0.45, 0.8, 0.5, 0.57)):
            y = 66 + index * 18
            paint.fill(rounded(left + 112, y, 128, 6, 3), fade(white, 0.18))
            paint.fill(rounded(left + 112, y, 128 * part, 6, 3),
                       heat(0.6) if index == 0 else rgba("#4a90ff"))
        paint.fill(rounded(left + 18, height - 60, 222, 32, 16), fade(white, 0.12))
        paint.fill(rounded(left + 21, height - 57, 52, 26, 13), rgba("#3584e4"))
        for index in range(1, 4):
            paint.dot(left + 47 + index * 56, height - 44, 5, fade(white, 0.75))


# ---- pictures with their marks -------------------------------------------

def _portrait():
    scene = Portrait()
    scene.set_facts(FACTS)
    scene.update(SNAPSHOT)
    wide = lambda w: w >= 700
    return scene, [
        lambda w, h: (min(230, (w - 268) / 2 - 78) + 2, 34) if wide(w) else (w / 2 - 34, h - 236),
        lambda w, h: (w / 2 + 112, h / 2 - 126) if wide(w) else (w / 2 + 112, 44),
        lambda w, h: (w - 26, 34) if wide(w) else (w / 2 - 34, h - 108)]


def _timeline():
    scene = Timeline(("load", "temperature"), 104)
    scene.facts, scene.guard = FACTS, 73
    scene.merge(example_rows())
    return scene, [lambda w, h: (w - 44, 28)]


def _ruler():
    scene = SpeedRuler()
    scene.facts = FACTS
    scene.update(SNAPSHOT)
    return scene, [lambda w, h: (24 + (w - 48) * 0.92 + 30, 112)]


def _limits():
    scene = LimitStrips()
    scene.set_names(["heat", "pl1", "cores"])
    scene.replace(example_rows())
    return scene, [lambda w, h: (w - 24, 12), lambda w, h: (min(300, w * 0.42) - 16, 142)]


def _flow():
    scene = PowerFlow()
    scene.facts = FACTS
    scene.update(SNAPSHOT, 4.2)
    return scene, [lambda w, h: (100, h / 2 - 44),
                   lambda w, h: (w - 34 - min(82, w * 0.17), h / 2 - 8 - min(82, w * 0.17))]


def _cooling():
    scene = CoolingPicture()
    scene.facts = {"platform": ["quiet", "balanced", "performance"], "has_fan": True,
                   "platform_match": {"power-saver": "quiet", "balanced": "balanced",
                                      "performance": "performance"}}
    scene.update({**SNAPSHOT, "sample": {**SAMPLE, "fan": 1450},
                  "platform": {"now": "balanced", "by_hand": False}})
    return scene, [
        lambda w, h: (196, 26) if w >= 620 else (w / 2 + 76, 26),
        lambda w, h: (270 + (w - 294) / 6 + 24, 48) if w >= 620 else (24 + (w - 48) / 6 + 22, 232)]


def _sensors():
    scene = ComputerMap()
    disks = [{"name": "nvme0n1", "kind": "nvme", "model": "", "bytes": 512e9}]
    row = lambda chip, kind, value, critical=None: {
        "chip": chip, "kind": kind, "value": value, "critical": critical,
        "label": "", "meaning": "", "disk": "nvme0n1" if chip == "nvme" else ""}
    scene.update(split_parts([
        row("coretemp", "temp", 58, 80), row("dell_smm", "fan", 1450),
        row("nvme", "temp", 42, 95), row("acpitz", "temp", 30), row("iwlwifi_1", "temp", 50)],
        disks), disks=disks)
    wide = lambda w: w >= scene.WIDE
    return scene, [
        lambda w, h: (w / 2 + 67, h / 2 - 67) if wide(w) else (w / 2 + 67, 33),
        lambda w, h: (28, h / 2 - 90) if wide(w) else (16, 196),
        lambda w, h: (w / 2 - 110, h / 2 - 50) if wide(w) else (w / 2 - 9, 180)]


def _chip():
    scene = ChipScene()
    scene.set_facts({**FACTS, "vendor": "Intel", "chip": {
        "core_cpus": [[0], [1], [2], [3]], "layout": "", "kind": "desktop", "year": 2017,
        "graphics": "Intel", "caches": {"L3": (1, 6144)}, "codename": "Kaby Lake",
        "process": "14 nm"}})
    scene.update({**SNAPSHOT, "guard": {**SNAPSHOT["guard"], "limit": 73}},
                 {"volts": {"0": 1.05}})

    def at(x, y, z):
        def place(w, _h):
            scene.scale = min(1.72, (w - 50) / 262)
            scene.cx, scene.cy = w / 2, 338
            return scene._spot(x, y, z)
        return place
    return scene, [at(-95, 40, 142), at(66, -40, 6), at(-95, 95, 0),
                   lambda w, h: (w - 12, 486)]


def _battery():
    scene = BatteryPack()
    battery = {"percent": 64, "status": "Discharging", "watts": 8.2, "charge_stop": 80,
               "cells": 3, "beside": 1, "cell_volts": 3.86, "chemistry": "Li-ion",
               "volts_design": 11.55}
    scene.update(battery, True, [
        (_("Lasts for another"), labels.duration(12240), ""),
        (_("A full battery lasts"), labels.duration(19140), "")])
    return scene, [
        lambda w, h: (30, 74),
        lambda w, h: (30, 154),
        lambda w, h: (min(660, w * 0.60) + 30, 130) if w >= 700 else (10, 414)]


def _method(name):
    return lambda: (MethodPicture(name), [lambda w, h: (w - 20, 18 if name == "kernel" else 70)])


def _rules():
    scene = RuleMap()
    scene.update({**DEFAULTS, "app_rules": True},
                 {**SNAPSHOT, "sample": {**SAMPLE, "batteries": [{"percent": 64}]}})
    return scene, [lambda w, h: (66, 22), lambda w, h: (w - 66, 22)]


def _low():
    scene = LowBattery()
    scene.update(20, 64, "balanced")
    return scene, [lambda w, h: (w - 18 - (w - 26) * 0.2, 14)]


def _desktop():
    scene = DesktopLink()
    side = lambda w: min(280, (w - 60) / 2)
    return scene, [lambda w, h: (w / 2 - 30 - side(w) + 2, 114),
                   lambda w, h: (w / 2 + 30 + side(w) - 8, 98)]


def _way():
    return UpdateWay(), [lambda w, h: (w / 2 + 28, 18)]


def _streams():
    scene = Streams()
    one = lambda name, watts, kind="user": {
        "name": name, "kind": kind, "watts": watts, "wh": 0, "busy": 1, "percent": 1}
    scene.update({"on_ac": False, "package": 7.4, "rest": 2.6, "draw": 12.4, "programs": [
        one("firefox", 2.7), one("org.gnome.Shell", 1.3), one("terminal", 0.8)]})
    return scene, [lambda w, h: (84, h / 2 - 78), lambda w, h: (w - 356, 64),
                   lambda w, h: (w - 356, h - 66)]


def _week():
    scene = WeekPlan()
    scene.update([NIGHT, WORK])
    return scene, [lambda w, h: (w * 0.52, 12)]


def _profile():
    scene = BeforeAfter()
    now = {**DEFAULTS, "ac_profile": "performance", "battery_profile": "balanced"}
    then = {**DEFAULTS, "schedule": [NIGHT], "turbo": "off", "charge_limit": 80}
    scene.update(now, then, {"charge": "percent", "laptop": True},
                 ("ac_profile", "battery_profile", "turbo", "schedule", "charge_limit"))
    side = lambda w: min((w - 96) / 2, 380)
    return scene, [
        lambda w, h: (w / 2 - 48 - side(w) / 2 + 58, 84) if w >= 620 else (w / 2 + 58, 84),
        lambda w, h: (w / 2 - 48 - side(w) / 2 + 26, 124) if w >= 620 else (w / 2 + 26, 124),
        lambda w, h: (w / 2 + 48 + side(w) - 14, 254) if w >= 620 else (
            w / 2 + min(w - 8, 380) / 2 - 14, 620)]


def _change():
    scene = ChangePicture(Change("max_percent", 100, 70))
    return scene, [lambda w, h: (w / 2 + 24 + ((w - 48) / 2 - 92) * 0.7, 8)]


def _dial():
    scene = TestDial()
    scene.update(0.6, 61, 78, ("61 °C", _("{time} left").format(time="0:24"), ""), [1])
    return scene, [lambda w, h: (w / 2 + 96, 34)]


def _picker():
    scene = FrequencyPicker(lambda _khz: None)
    scene.choices = list(range(1_200_000, 3_300_001, 100_000))
    scene.base, scene.enabled = FACTS["base_khz"], True
    scene.set_chosen(2_700_000)
    scene.show(speed=2_640_000.0)
    scene.set_can_target(False)
    return scene, [lambda w, h: (w * 0.36, 92)]


def _search():
    scene = TuneChart()
    scene.update([(_("Stock"), Measured(3.06e6, 61, 24.1), 1),
                  ("−20 " + _("mV"), Measured(3.07e6, 59, 22.9), 1),
                  ("−30 " + _("mV"), Measured(3.08e6, 57, 21.8), 1),
                  ("−40 " + _("mV"), None, 0.4)], 73)
    return scene, [lambda w, h: (min(210, w * 0.34) - 6, 50)]


def _preferences():
    scene = WidgetPicture()
    scene.update({**prefs.DEFAULTS, "widget_opacity": 80}, SNAPSHOT)
    return scene, [lambda w, h: (w - 22, 34)]


def topics():
    """(title, icon, page to open, lead, [(picture, words of its marks)], points, tip)"""
    modes = [
        (_("Automatic"), _("Chooses by itself. The best for every day.")),
        (_("Power Saver"), _("No turbo, little heat, quiet fans.")),
        (_("Balanced"), _("Full speed when it is needed, slower at rest.")),
        (_("Performance"), _("The highest speed all the time, for games and long work.")),
    ]
    return [
        (_("Overview"), "acfm-overview-symbolic", "overview",
         _("What the processor is doing right now."),
         [(_portrait, [
             _("Temperature. The mark on the scale is where the thermal guard starts."),
             _("The real cores. The brighter one glows, the busier it is. Point at one to "
               "see its frequency and its threads."),
             _("Average speed of the cores. Power and load are read the same way.")]),
          (_timeline, [
              _("The last minutes. Point at a chart to read all values of that moment.")])],
         [f"<b>{GLib.markup_escape_text(name)}.</b> {GLib.markup_escape_text(text)}"
          for name, text in modes],
         _("The same four modes are in the top bar widget and in the quick settings.")),
        (_("Processor"), "acfm-processor-symbolic", "processor",
         _("How fast the cores run, and why not faster."),
         [(_ruler, [_("Each dot is a core. The coloured area is turbo boost.")]),
          (_limits, [
              _("What holds the processor back at this moment."),
              _("“Several busy cores” is normal: only one or two may reach the highest "
                "turbo.")])],
         [_("“Highest frequency” limits the speed in every mode, for example for a cooler "
            "laptop.")], ""),
        (_("Power"), "acfm-plug-symbolic", "power",
         _("Where the electricity comes from and where it goes."),
         [(_chip, [
             _("The lid, or the copper plate of a laptop. The button below the picture "
               "takes it off and puts it back."),
             _("The cores with their load. The picture is a scheme: the numbers are real, "
               "the places are not."),
             _("Electricity on its way in: the more watts, the more light."),
             _("The readings at this moment.")]),
          (_flow, [_("The source: mains or battery."),
                   _("What the processor uses now, and how much it may use.")]),
          (_cooling, [
              _("The fan of the processor. Where there is no sensor, there is no number."),
              _("Modes of the maker, from quiet to fast. Your mode stands below the one it "
                "switches on.")]),
          (_sensors, [
              _("“Sensors” shows the whole computer. In the middle is the processor."),
              _("A part with its main reading. Press it to see only its sensors."),
              _("The hotter a part is, the warmer and faster is the light that runs from "
                "it.")]),
          (_battery, [
              _("The electronics of the battery. The light shows which way the energy runs."),
              _("The cells. Their number follows from the voltage. The dashed line is where "
                "charging stops, on laptops that allow it."),
              _("How long it lasts. Forecasts change with your work.")]),
          (_streams, [
              _("All that the computer uses now. On mains only the processor is measured."),
              _("The programs that work, by their share of the processor."),
              _("What stays without any program: the processor at rest, the screen, the "
                "radio.")])],
         [_("No fan, or no temperature of a disk? “Find all sensors” in “Sensors” tries the "
            "drivers of Linux that Ubuntu does not load by itself. On a Dell this works also for models "
            "that are not on the list of Linux."),
          _("If the computer freezes in a search, restart it. The program writes down each "
            "driver before it starts, so it knows which one it was and leaves it out from "
            "then on. “Undo” takes away at once what a search has added."),
          _("“Fan at full speed” is there on the Dell computers that allow it. It stays on "
            "also with the window closed and after a restart. When you switch it off or "
            "remove the program, the computer controls the fan itself again."),
          _("Many laptops tell the speed of their fan only to their own controller. The "
            "program finds the place in the tables of the firmware and only reads there. A "
            "percentage means that this laptop does not tell the turns."),
          _("On the left are the parts: processor, programs, battery, fan, sensors and "
            "history."),
          _("“History” shows a day, a week or a month, and how much longer the battery lasts "
            "in Power Saver. The service writes it also while the window is closed."),
          _("If you change the cooling with the Fn key, the program leaves it so until your "
            "mode changes."),
          _("Below are the last day with a forecast, the wear, and all that Linux knows about "
            "the battery.")],
         _("Only real sensors are shown. What a computer does not measure is left out.")),
        (_("Automation"), "acfm-automation-symbolic", "automation",
         _("What Automatic does without you."),
         [(_rules, [_("The reasons, the strongest on top. The bright line is in force."),
                    _("The mode that follows.")]),
          (_week, [_("The schedule: at these times the mode is fixed, for example quiet at "
                     "night.")]),
          (_low, [_("The mark is the charge at which Power Saver begins, 20 % at first. Set "
                    "another one, or switch it off, under “Automatic mode”.")])],
         [_("A low battery comes before every other mode. If you choose a mode after that, it "
            "stays until the computer is plugged in."),
          _("Add the process name of a game or an editor, and its start switches to "
            "Performance."),
          _("The thermal guard lowers the frequency step by step when it is too hot and "
            "gives it back later."),
          _("Warnings come as notifications: too hot, a fan that stopped, a battery that "
            "drains fast. Each can be switched off.")],
         _("Keep the thermal guard on.")),
        (_("Power mode in Ubuntu"), "preferences-system-symbolic", "",
         _("Settings of Ubuntu, page Power: the same modes, one control."),
         [(_desktop, [
             _("The power mode that you choose in the settings of Ubuntu."),
             _("This program takes it over at once, as if you had pressed its own button. The "
               "other way round, Ubuntu shows the mode that is in force here.")])],
         [_("Ubuntu knows no Automatic. A mode from there stays on; to return, choose Automatic "
            "in this program, in the widget or in the quick settings."),
          _("While Automatic works, Ubuntu shows the mode that it has chosen."),
          _("“Automatic Power Saver” of Ubuntu works, too: at a low battery it asks this "
            "program. To switch saving off completely, switch it off in both places."),
          _("Programs may ask for a mode while they work, for example a game or an update. The "
            "page Automation shows who has asked. A mode that you choose after that comes "
            "first."),
          _("The tile of GNOME for the power mode is hidden while the tile “Processor” is there, "
            "because both do the same. Without the widget it comes back.")],
         _("The thermal guard and your limits stay in force, whichever way you choose the "
           "mode.")),
        (_("Profiles"), "acfm-profile-symbolic", "automation",
         _("All settings in one file, and what a profile would change before you use it."),
         [(_profile, [
             _("A day as a ring: midnight on top, noon below. The colour is the mode at that "
               "time. Outside on mains."),
             _("The inner ring is the same day on battery. In the middle is the mode you "
               "chose."),
             _("What the rings cannot show: highest speed, turbo, thermal guard, charge "
               "limit. A coloured frame means that it changes.")]),
          (_change, [_("Each change has its own line: now on the left, with the profile on the "
                       "right. The mark is the present value.")])],
         [_("“Save my settings as a profile” asks for a name and for the parts that go in. "
            "What you leave out stays unchanged when the profile is used."),
          _("“Save as a file” makes a text file with the ending .acfm. Send it to others or "
            "take it to another computer. A double click opens the comparison."),
          _("“Open a file” reads such profiles, and also auto-cpufreq.conf of the program "
            "auto-cpufreq. Frequencies in kHz from there are recalculated into percent of your "
            "processor."),
          _("Before a profile of someone else is used for the first time, you confirm that you "
            "take the responsibility. If its file changes later, you are asked again."),
          _("Settings that this computer does not have are skipped, and the reason is shown."),
          _("Overclocking, undervolting and fixed frequencies are never part of a profile."),
          _("“Undo” in the message, or later “Back to the settings before”, brings your settings "
            "back."),
          _("In the terminal: {commands}. The last one asks you to type yes.").format(
              commands="auto-cpufreq-mod --export FILE, --show FILE, --import FILE")],
         _("Read the comparison before you agree. Pay attention to the thermal guard.")),
        (_("Control"), "acfm-control-symbolic", "control",
         _("Two ways to decide when turbo goes on, and a fair comparison."),
         [(_method("kernel"), [
             _("The processor decides itself: the speed follows the work at once.")]),
          (_method("watch"), [
              _("The program watches turbo: it looks every two seconds. Short tasks run "
                "without turbo, long ones get it a little later.")])],
         [_("“Compare on this computer” gives both ways the same work and measures speed, "
            "energy and heat.")],
         _("If you are not sure, let the processor decide.")),
        (_("Tools"), "acfm-tools-symbolic", "tools",
         _("Test the cooling, find what loads the processor, save the readings."),
         [(_dial, [_("Temperature under full load. The test stops at the limit by "
                     "itself.")])],
         [_("If it gets hot within a minute, look for dust or old thermal paste."),
          _("“Busiest programs” can also end a program of yours.")], ""),
        (_("Expert"), "acfm-expert-symbolic", "expert",
         _("Fixed frequency, overclocking and a lower voltage. Closed until you accept "
           "the risk."),
         [(_picker, [_("Click a bar to choose the frequency, then switch it on.")]),
          (_search, [_("The search goes step by step and compares speed, heat and "
                       "power.")])],
         [_("Every change is undone if you do not keep it, if it gets too hot, and after "
            "a crash."),
          _("Many computers do not allow all of it. The page tells what yours allows.")],
         _("The BIOS is the better place for overclocking and a lower voltage. "
           "Use this section only when the BIOS has no such settings, as in many "
           "laptops.")),
        (_("Preferences"), "emblem-system-symbolic", "",
         _("The gear on the right of the title bar, or Ctrl + comma."),
         [(_preferences, [_("Pictures show at once what you change: here the place and the "
                            "readings of the widget, with your real numbers.")])],
         [_("On the left are the topics: Appearance, Readings, Top bar widget, Processor and "
            "battery, Updates."),
          _("The search finds a setting by its name or its description and leads to it."),
          _("“Processor and battery” shows what is set now. A click on a line opens the page "
            "on which it is changed.")],
         _("Everything is saved at once. About, then Reset brings back the first state.")),
        (_("Top bar widget"), "acfm-widget-symbolic", "",
         _("The processor at a glance, without opening the window."),
         [(lambda: (PanelPicture(), [lambda w, h: (w / 2 + 190, 17),
                                     lambda w, h: (w / 2 + 205, 62)]),
           [_("Load of the cores and the readings you chose."),
            _("A click opens the readings, the charts and the modes.")])],
         [_("Place, opacity, readings and language are in Preferences.")],
         _("No widget after the installation? Log out and in once.")),
        (_("Updates and privacy"), "acfm-link-symbolic", "",
         _("What leaves your computer, and when."),
         [(_way, [_("Each release is signed. Ubuntu refuses a package that somebody has "
                    "changed.")])],
         [_("“Together with the updates of Ubuntu” (About, Updates) adds the page on GitHub to "
            "the sources of Ubuntu. New versions then come with all other updates. The same "
            "switch removes it again."),
          _("The program asks GitHub for a new version when you press the button, or once "
            "a day if you allow it."),
          _("An update is installed only if its checksum is right, and after your "
            "password."),
          _("The history of the readings stays on this computer. Names of programs are not "
            "stored at all."),
          _("You read a problem report first and send it on GitHub yourself.")],
         _("Nothing else is ever sent.")),
    ]


def questions():
    return [
        (_("The processor does not reach its highest frequency"),
         _("Open the Processor page under load: it names the reason. With several busy "
           "cores this is normal.")),
        (_("The frequency jumps all the time"),
         _("This is right: between tasks the processor slows down and saves power.")),
        (_("Another program also controls the processor"),
         _("Two such programs undo each other. Switch off the one that is named.")),
        (_("There is no “Power Mode” in the quick settings"),
         _("Its place has been taken by the tile “Processor” with the same modes.")),
        (_("Power Saver is on, but I did not choose it"),
         _("The battery is low, or a program has asked for it. The page Automation shows the "
           "reason. Choose another mode, and it stays.")),
        (_("The service is not running"),
         _("Press the button in the window. If it does not help, send a problem report: "
           "it holds the last messages of the service.")),
        (_("How do I get back to the stock state?"),
         _("About, then Reset. Removing the program also brings everything back.")),
    ]


class HelpDialog(Adw.Dialog):
    def __init__(self, window):
        super().__init__(title=_("Help"), content_width=860, content_height=860)
        self.window = window
        self.views = Adw.NavigationView()
        self.set_child(self.views)
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(title=_("Pages"))
        self.rows = []
        for topic in topics():
            title, icon, _page, lead = topic[:4]
            row = Adw.ActionRow(title=title, subtitle=lead, activatable=True)
            row.add_prefix(Gtk.Image(icon_name=icon, pixel_size=22, margin_end=4))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, t=topic: self.open(t))
            group.add(row)
            self.rows.append(row)
        page.add(group)
        asked = Adw.PreferencesGroup(title=_("Questions and problems"))
        for question, answer in questions():
            row = Adw.ExpanderRow(title=question)
            row.add_row(Gtk.Label(label=answer, wrap=True, xalign=0, margin_top=12,
                                  margin_bottom=12, margin_start=14, margin_end=14))
            asked.add(row)
        page.add(asked)
        self._push(_("Help"), page)

    def _push(self, title, child):
        view = Adw.ToolbarView(content=child)
        view.add_top_bar(Adw.HeaderBar())
        self.views.push(Adw.NavigationPage(title=title, child=view))

    def open(self, topic):
        title, _icon, target, lead, pictures, points, tip = topic
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=8,
                      margin_bottom=28, margin_start=18, margin_end=18)
        box.append(Gtk.Label(label=lead, wrap=True, xalign=0, css_classes=["title-3"]))
        number = 1
        for make, words in pictures:
            scene, places = make()
            picture = Gtk.Overlay(child=scene, margin_top=14, margin_bottom=14,
                                  margin_start=10, margin_end=10)
            picture.add_overlay(Badges(places, number))
            card = Gtk.Box(css_classes=["card"])
            card.append(picture)
            box.append(card)
            for text in words:
                line = Gtk.Box(spacing=12)
                line.append(Badge(number))
                line.append(Gtk.Label(label=text, wrap=True, xalign=0, hexpand=True))
                box.append(line)
                number += 1
        for text in points:
            line = Gtk.Box(spacing=12, margin_start=8)
            line.append(Gtk.Label(label="•", valign=Gtk.Align.START, css_classes=["accent"]))
            line.append(Gtk.Label(label=text, wrap=True, xalign=0, hexpand=True,
                                  use_markup=text.startswith("<b>")))
            box.append(line)
        if tip:
            hint = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4,
                           css_classes=["help-tip"])
            hint.append(Gtk.Label(label=_("Tip"), xalign=0, css_classes=["heading"]))
            hint.append(Gtk.Label(label=tip, wrap=True, xalign=0))
            box.append(hint)
        if target:
            button = Gtk.Button(label=_("Open this page"), halign=Gtk.Align.START,
                                css_classes=["pill", "suggested-action"])
            button.connect("clicked", self._go, target)
            box.append(button)
        self._push(title, Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            child=Adw.Clamp(maximum_size=860, child=box)))

    def _go(self, _button, target):
        self.window.stack.set_visible_child_name(target)
        self.close()
