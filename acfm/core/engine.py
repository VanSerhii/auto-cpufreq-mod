"""One place that decides what the CPU should do, and why.

Mains and battery profiles, program rules, a mode chosen by hand and the
thermal guard all meet in decide(), so they cannot overwrite each other.
"""
import logging
import time
from collections import deque
from dataclasses import dataclass, field

from ..hw.battery import is_laptop
from ..hw.board import DELL, Board
from ..hw.charge import ChargeLimit
from ..hw.cpu import Cpu
from ..hw.details import Details
from ..hw.limits import LimitReasons
from ..hw.msr import Msr
from ..hw.overclock import MAX_STEPS, Overclock
from ..hw.fan_boost import FanBoost
from ..hw.platform import Platform
from ..hw.sensors import Sensors
from ..hw.sysfs import Sysfs
from .alerts import Alerts
from .driver_watch import DriverWatch
from .guard import ThermalGuard, default_limit
from .history import flatten
from .journal import Journal, discharging
from .programs import Programs
from .schedule import planned
from .settings import InvalidSetting, validate
from .watcher import TurboWatcher

APP_SCAN_SECONDS = 5
BUSY_PERCENT = 10  # Below this load nothing really holds the processor back.
HISTORY_TICKS = 95  # A little over three minutes, for the charts.

log = logging.getLogger("auto-cpufreq-mod")


@dataclass(frozen=True)
class Decision:
    profile: str
    turbo: bool
    max_percent: int
    reason: str  # "low", "hold", "manual", "app", "schedule", "ac", "battery" or "fixed"
    fixed: dict = field(default_factory=dict)


def highest_percent(settings, on_ac):
    return (not on_ac and settings["battery_percent"]) or settings["max_percent"]


def charge_level(batteries):
    """Percent of all batteries together, or None."""
    full = [b.get("energy_full") for b in batteries]
    if batteries and all(full) and all(b.get("energy") is not None for b in batteries):
        return 100 * sum(b["energy"] for b in batteries) / sum(full)
    known = [b["percent"] for b in batteries if b.get("percent") is not None]
    return sum(known) / len(known) if known else None


def asked_for(holds, low):
    """(mode, reason, program) that goes before everything else, or None. Saving wins."""
    if low:
        return "power-saver", "low", ""
    # The desktop itself asks at one time only: when the battery is low.
    why = lambda app: "low" if app.startswith("org.gnome.SettingsDaemon") else "hold"
    return next(((hold["profile"], why(hold["app"]), hold["app"])
                 for profile in ("power-saver", "performance")
                 for hold in holds if hold["profile"] == profile), None)


def decide(settings, on_ac, app_running, guard_percent=100, watched=None, moment=None,
           asked=None):
    rule = planned(settings["schedule"], on_ac, moment) if moment else None
    if asked:
        profile, reason = asked[:2]
    elif settings["mode"] != "auto":
        profile, reason = settings["mode"], "manual"
    elif settings["app_rules"] and app_running:
        profile, reason = "performance", "app"
    elif rule:
        profile, reason = rule["profile"], "schedule"
    elif on_ac:
        profile, reason = settings["ac_profile"], "ac"
    else:
        profile, reason = settings["battery_profile"], "battery"

    # A frequency chosen by a professional comes before the user's own limits,
    # but never before the thermal guard.
    fixed = settings["fixed"] if settings["expert"] else {}
    turbo = {"on": True, "off": False}.get(settings["turbo"], profile != "power-saver")
    if watched is not None and settings["turbo"] == "auto" and (
            profile != "power-saver" and (asked or settings["mode"] != "performance")):
        turbo = watched
    if profile == "balanced" and not on_ac:
        profile = "balanced-battery"
    percent = min(highest_percent(settings, on_ac), guard_percent)
    if fixed:
        turbo, percent, reason = True, guard_percent, "fixed"
    if guard_percent < 100:
        turbo = False
    return Decision(profile, turbo, percent, reason, fixed)


class Engine:
    def __init__(self, store, fs=None, clock=time.monotonic, msr=None, board=None,
                 wall=time.time):
        self.fs = fs or Sysfs()
        self.board = board or Board(self.fs)
        self.store, self.search = store, None
        self.watch = DriverWatch(self.fs, store.path.with_name("drivers.json"), clock)
        if self.watch.guilty:
            log.warning("Left out after a crash: %s", ", ".join(self.watch.guilty))
            self._leave_out(self.watch.guilty)
        self.watch.begin(store.values["board_drivers"])
        self.board.restore(store.values["board_drivers"])
        self.clock, self.wall = clock, wall
        self.cpu = Cpu(self.fs)
        self.sensors = Sensors(self.fs, clock, self.board.laptop_fan())
        msr = msr or Msr(self.fs)
        self.limits = LimitReasons(msr, self.cpu)
        self.details = Details(self.fs, self.cpu, msr, clock, self.sensors.is_no_limit,
                               self.sensors)
        self.overclock = Overclock(
            self.fs, self.cpu, store.path.with_name("overclock-active.json"), msr,
            self.sensors.is_no_limit)
        if store.values["expert"]:
            self.overclock.find_volts()
        if self.overclock.recovered and store.values["overclock"]:
            store.update({"overclock": {}})  # It may be what crashed the computer.
        saved = store.values["overclock"]
        if saved != self.overclock.possible(saved):
            store.update({"overclock": self.overclock.possible(saved)})
        self.trial = None  # (values, end): undone by itself unless it is kept.
        self.guard = ThermalGuard()
        self.watcher = TurboWatcher()
        self.charge = ChargeLimit(self.fs)
        self.platform = Platform(self.fs)
        self.fan = FanBoost(self.fs, clock, store.values["fan_full"])
        self.holds = {}  # {cookie: {"profile", "reason", "app"}}, asked for over D-Bus
        self.asked = None
        self.low_refused = False  # The user chose another mode at a low battery.
        self.decision = None
        self.problems = []
        self.oc_pause = ""
        self.app = ""
        self._app_checked = None
        self.history = deque(maxlen=HISTORY_TICKS)
        self.journal = Journal(store.path.with_name("history.db"), wall)
        self.programs = Programs(self.fs, clock)
        self.alerts, self.alert = Alerts(), None
        self.max_khz = self.cpu.describe()["max_khz"]
        self.sample = self._read_sample()

    @property
    def guard_limit(self):
        return self.store.values["guard_limit"] or default_limit(
            self.sensors.temp_critical
        )

    def _read_sample(self):
        total, cores = self.sensors.load()
        on_ac, batteries = self.sensors.supply()
        return {
            "time": self.clock(),
            "temperature": self.sensors.temperature(),
            "power": self.sensors.package_power(),
            "load": total,
            "core_load": {str(k): v for k, v in cores.items()},
            "core_khz": {
                str(k): v for k, v in
                self.sensors.frequencies(self.cpu.online).items()
            },
            "fan": self.sensors.fan(),
            "fan_percent": self.sensors.fan_percent(),
            "on_ac": on_ac,
            "batteries": batteries,
        }

    def _find_app(self, now):
        settings = self.store.values
        if not settings["app_rules"]:
            self.app, self._app_checked = "", None
            return
        if self._app_checked is not None and now - self._app_checked < APP_SCAN_SECONDS:
            return
        self._app_checked = now
        running = self.sensors.running_programs()
        # Whole names only: "obs" must not match "jobs".
        self.app = next(
            (a for a in settings["apps"] if a.lower()[:15] in running), "")

    def tick(self):
        """Measure, decide and apply. Returns the new snapshot."""
        now = self.clock()
        self.watch.tick()
        self.sample = self._read_sample()
        self._find_app(now)
        settings = self.store.values
        if settings["guard"]:
            self.guard.update(self.sample["temperature"], self.guard_limit, now)
        else:
            self.guard.reset()
        if self.trial and now < self.trial[1]:
            # Nothing else may hold the processor back, or a trial shows nothing.
            settings = {**settings, "mode": "performance", "turbo": "on",
                        "max_percent": 100, "battery_percent": 0, "fixed": {}}
        watched = None
        if settings["method"] == "watch":
            watched = self.watcher.update(
                self.sample["load"], self.sample["core_load"].values(),
                self.sample["temperature"], self.guard_limit, now)
        self.asked = None if self.trial and now < self.trial[1] else asked_for(
            self.holds.values(), self._battery_is_low() and not self.low_refused)
        self.decision = decide(
            settings, self.sample["on_ac"], bool(self.app), self.guard.max_percent, watched,
            self._local_time(), self.asked)
        # Applied on every tick. It costs only reads while nothing changed, and
        # it repairs values that the firmware or resume from sleep has reset.
        self.problems = self.cpu.apply(
            self.decision.profile, self.decision.turbo, self.decision.max_percent,
            self.decision.fixed,
            settings["quick"] and self.sample["on_ac"]
            and self.decision.profile != "power-saver")
        self.problems += self.platform.apply(
            settings["platform"], self.decision.profile, self.guard.active)
        self.problems += self.fan.apply(settings["fan_full"])
        wanted, self.oc_pause = self._overclock_now(now)
        self.problems += self.overclock.apply(wanted)
        self.problems += self.charge.apply(self._charge_now())
        self.sample["turbo"] = self.cpu.turbo()
        self.sample["held"] = self._held_back(settings)
        self.history.append({
            "time": self.sample["time"], "held": self.sample["held"],
            "turbo": self.sample["turbo"],
            "core_load": self.sample["core_load"],
            **flatten({"sample": self.sample})})
        self._remember(settings, now)
        return self.snapshot()

    def _battery_is_low(self):
        level = charge_level(self.sample["batteries"])
        low = not self.sample["on_ac"] and level is not None and (
            level <= self.store.values["low_percent"])
        if not low:
            self.low_refused = False  # Asked again the next time.
        return low

    def _local_time(self):
        time.tzset()  # The user may have changed the time zone.
        return time.localtime(self.wall())

    def _remember(self, settings, now):
        draw = discharging(self.sample["batteries"])
        self.journal.add(self.sample, self.decision.profile, self.max_khz)
        self.programs.update(self.sample, draw)
        self.alert = self.alerts.update(
            self.sample, self.sensors.temp_critical, self.journal.usual_draw(), draw,
            settings["alerts"], now, self.wall(), self.programs.top())

    def _charge_now(self):
        settings = self.store.values
        if settings["charge_once"]:
            levels = [b["percent"] or 0 for b in self.sample["batteries"]]
            if not self.sample["on_ac"] or not levels or min(levels) >= 99:
                self.store.update({"charge_once": False})  # Full, or on the way.
            else:
                return 0
        return settings["charge_limit"]

    def _held_back(self, settings):
        """What keeps a busy processor from its top speed; None while idle."""
        if (self.sample["load"] or 0) < BUSY_PERCENT:
            return None
        found = self.limits.read()
        if self.guard.active:
            found.append("guard")
        if self.decision.fixed or highest_percent(settings, self.sample["on_ac"]) < 100 or not (
                self.decision.turbo or self.guard.active):
            found.append("settings")
        return found

    def _overclock_now(self, now):
        """(values to put in force, why they are on hold or "")."""
        settings = self.store.values
        if self.trial and now >= self.trial[1]:
            self.trial = None
        values = self.trial[0] if self.trial else settings["overclock"]
        if not settings["expert"] or not values:
            return {}, ""
        # A lower voltage only cools and saves, so it stays when the rest pauses.
        cooler = {"uv": values["uv"]} if values.get("uv") else {}
        if values.keys() == cooler.keys():
            return values, ""
        pause = ("no-sensor" if self.sample["temperature"] is None
                 else "guard-off" if not settings["guard"]
                 else "hot" if self.guard.active
                 else "battery" if not self.sample["on_ac"] else "")
        return (cooler, pause) if pause else (values, "")

    def _check_overclock(self, values):
        if values.get("steps", 0) > MAX_STEPS:
            raise InvalidSetting(f"steps: must be from 0 to {MAX_STEPS}")
        try:
            self.overclock.check(values)
        except ValueError as error:
            raise InvalidSetting(str(error)) from None

    def try_overclock(self, values, seconds):
        """Put values in force for a short time only."""
        values = validate({"overclock": values})["overclock"]
        if type(seconds) is not int or not 5 <= seconds <= 300:
            raise InvalidSetting("seconds: must be from 5 to 300")
        if not self.store.values["expert"]:
            raise InvalidSetting("The risk has not been accepted")
        self._check_overclock(values)
        self.trial = (values, self.clock() + seconds)
        return self.tick()

    def update_settings(self, changes):
        changes = validate(changes)
        if changes.get("expert"):
            self.overclock.find_volts()
        if changes.get("overclock"):
            self._check_overclock(changes["overclock"])
        for kind, khz in changes.get("fixed", {}).items():
            if khz not in self.cpu.fixed_choices().get(kind, ()):
                raise InvalidSetting(f"fixed: {khz} kHz is not a choice here")
        if (changes.get("fixed") or changes.get("overclock")) and not (
                changes.get("expert", self.store.values["expert"])):
            raise InvalidSetting("The risk has not been accepted")
        if changes.get("fan_full") and not self.fan.paths:
            raise InvalidSetting("fan_full: this fan cannot be controlled")
        if changes.get("expert") is False:
            changes = {**changes, "fixed": {}, "overclock": {}}
        if "overclock" in changes:
            self.trial = None
            self.overclock.recovered = False
        gone = [n for n in self.store.values["board_drivers"]
                if n not in changes.get("board_drivers", self.store.values["board_drivers"])]
        if DELL in gone:
            changes = {**changes, "fan_full": False}
        self.store.update(changes)
        if gone:
            self._forget_drivers(gone)
        if "mode" in changes:
            self.low_refused = self._battery_is_low()
        self._app_checked = None
        return self.tick()

    def _plan(self):
        return self.board.plan(self.sensors.portable or is_laptop(self.fs),
                               self.sensors.has_fan, self.store.values["blocked_drivers"])

    def _leave_out(self, names):
        values = self.store.values
        self.store.update({
            "board_drivers": [n for n in values["board_drivers"] if n not in names],
            "blocked_drivers": [*values["blocked_drivers"],
                                *(n for n in names if n not in values["blocked_drivers"])],
            "fan_full": values["fan_full"] and DELL not in names})

    def search_sensors(self):
        """One driver for each step of this generator. Tells its progress in
        `self.search`, so that the window can show it."""
        plan = self._plan()
        self.search = state = {"drivers": [name for _kind, name in plan], "step": 0,
                               "tried": [], "found": [], "failed": [], "running": True}
        done = set()
        try:
            for step, (kind, name) in enumerate(plan):
                if kind in done:
                    continue
                state["step"] = step
                yield state
                if not self.watch.begin([name]):
                    break
                found = self.board.attempt(kind, name)
                state["tried"].append(name)
                if found:
                    done.add(kind)
                    state["found"].append(name)
                    self.store.update(
                        {"board_drivers": [*self.store.values["board_drivers"], name]})
                self.watch.end()
                self.watch.begin(state["found"])
                if found is None:
                    state["failed"].append(name)
                    self._leave_out([name])
                    self.board.forget([name])
            state["step"] = len(plan)
        finally:
            state["running"] = False
            self._sensors_changed()
        self.tick()

    def find_board_sensors(self):
        """The whole search at once. True if there is something new."""
        for _state in self.search_sensors():
            pass
        return bool(self.search["found"])

    def _sensors_changed(self):
        self.sensors.find_fans()
        self.fan.find(self.store.values["fan_full"])

    def _forget_drivers(self, names):
        self.fan.restore()  # While its driver is still there
        self.watch.end()
        self.board.forget(names)
        self.search = None
        self._sensors_changed()

    def snapshot(self):
        decision = self.decision
        return {
            "sample": self.sample,
            "cpu": self.cpu.state(),
            "mode": self.store.values["mode"],
            "profile": decision.profile if decision else "",
            "reason": decision.reason if decision else "",
            "app": self.app,
            "asked_by": self.asked[2] if self.asked else "",
            "watcher": self.watcher.why if self.store.values["method"] == "watch" else "",
            "guard": {
                "enabled": self.store.values["guard"],
                "available": self.sensors.temp_path is not None,
                "active": self.guard.active,
                "limit": self.guard_limit,
                "max_percent": self.guard.max_percent,
            },
            "expert": {
                "overclock": self.overclock.applied,
                "pause": self.oc_pause,
                "trial_left": max(0, round(self.trial[1] - self.clock()))
                if self.trial else 0,
                "recovered": self.overclock.recovered,
            },
            "power": self._power_now(),
            "platform": self.platform.state(),
            "problems": self.problems,
            "search": self.search,
            "alert": self.alert,
        }

    def _power_now(self):
        """Laptops change their limit while they run, for example on battery."""
        return {"power_limit": self.sensors.power_limit(),
                "power_scale": self.sensors.power_scale()}

    def capabilities(self):
        return {
            **self.cpu.describe(),
            "chip": self.details.describe(),
            "temp_critical": self.sensors.temp_critical,
            "temp_source": self.sensors.temp_source,
            "has_power": bool(self.sensors.rapl or self.sensors.power_paths),
            **self._power_now(),
            "power_typical": self.sensors.typical_power(),
            "overclock": self.overclock.describe(),
            "charge": self.charge.kind,
            "platform": self.platform.choices,
            "platform_match": {mode: self.platform.match(mode)
                               for mode in ("power-saver", "balanced", "performance")},
            "has_fan": self.sensors.has_fan,
            "fan_full": bool(self.fan.paths),
            "fan_source": self.sensors.laptop_fan.source,
            "laptop": is_laptop(self.fs),
            "sensor_chips": self.sensors.chips(),
            "board_search": bool(self._plan()),
            "reasons": [*self.limits.names, "guard", "settings"],
        }

    def close(self):
        self.journal.close()
        self.watch.end()
        # The charge limit stays, or the battery would fill up while the computer
        # is off. Only removing the program takes it back.
        return (self.fan.restore() + self.overclock.apply({}) + self.platform.restore()
                + self.cpu.restore())
