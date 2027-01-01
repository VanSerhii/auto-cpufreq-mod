"""Service settings: checked on the way in, saved in one step."""
import json
import os
import tempfile
from pathlib import Path

from ..hw.board import KNOWN
from ..hw.platform import NAMES as PLATFORM_NAMES

MODES = ("auto", "power-saver", "balanced", "performance")
SOURCE_PROFILES = ("power-saver", "balanced", "performance")
TURBO = ("auto", "on", "off")

DEFAULTS = {
    "mode": "auto",
    "ac_profile": "balanced",
    "battery_profile": "power-saver",
    "turbo": "auto",
    "max_percent": 100,
    "battery_percent": 0,  # The same on battery; 0 = no own limit there
    "low_percent": 20,  # Power Saver at this charge or less; 0 = never
    "guard": True,
    "guard_limit": 0,  # 0 = choose from the CPU's own critical temperature
    "app_rules": False,
    "method": "kernel",  # Who decides about turbo: the kernel or our watcher
    "platform": "auto",  # The maker's mode: by our mode, "keep", or a fixed name
    "quick": True,       # React faster after waiting; only on mains
    "charge_limit": 0,   # Percent; 0 = charge the battery fully
    "charge_once": False,  # Fill it one time in spite of the limit
    # Times with a mode of their own, for Automatic: [{"on", "from", "to" in minutes
    # after midnight, "days" 0 = Monday, "profile", "mains"}]. The first that fits wins.
    "schedule": [],
    "alerts": {"hot": True, "fan": True, "drain": True},
    "fan_full": False,   # The fan at full speed, where it can be given back
    "board_drivers": [],  # Found by the search for sensors
    "blocked_drivers": [],  # The computer has crashed with them: never again
    # For professionals. Nothing here works until the risk has been accepted.
    "expert": False,
    "fixed": {},      # {kind of core: kHz}; empty = the frequency may vary
    "overclock": {},  # "pl1", "pl2" in W, "steps" of 100 MHz, "uv" mV lower
    "apps": ["steam", "gamescope", "blender", "ffmpeg", "HandBrakeCLI"],
}


class InvalidSetting(ValueError):
    pass


def _choice(values):
    def check(value):
        if value not in values:
            raise InvalidSetting(f"must be one of {', '.join(values)}")
        return value
    return check


def _number(low, high, also=()):
    def check(value):
        if type(value) is not int or not (low <= value <= high or value in also):
            raise InvalidSetting(f"must be a whole number from {low} to {high}")
        return value
    return check


def _flag(value):
    if type(value) is not bool:
        raise InvalidSetting("must be true or false")
    return value


def _apps(value):
    if not isinstance(value, list) or len(value) > 100:
        raise InvalidSetting("must be a list of up to 100 names")
    names = []
    for name in value:
        if not isinstance(name, str) or not 0 < len(name.strip()) <= 64:
            raise InvalidSetting("each name must have 1 to 64 characters")
        if name.strip() not in names:
            names.append(name.strip())
    return names


def _drivers(value):
    if not isinstance(value, list) or not all(name in KNOWN for name in value):
        raise InvalidSetting("unknown driver")
    return list(dict.fromkeys(value))


def _numbers(names, low, high):
    def check(value):
        if not isinstance(value, dict):
            raise InvalidSetting("must be an object")
        for name, number in value.items():
            if name not in names:
                raise InvalidSetting(f"unknown name: {name}")
            if type(number) is not int or not low <= number <= high:
                raise InvalidSetting(f"must be whole numbers from {low} to {high}")
        return dict(value)
    return check


def _schedule(value):
    if not isinstance(value, list) or len(value) > 12:
        raise InvalidSetting("must be a list of up to 12 times")
    clean = []
    for rule in value:
        if not isinstance(rule, dict) or rule.keys() != {
                "on", "from", "to", "days", "profile", "mains"}:
            raise InvalidSetting("each time needs on, from, to, days, profile and mains")
        minutes = _number(0, 1439)
        days = rule["days"]
        if not isinstance(days, list) or not all(
                type(day) is int and 0 <= day <= 6 for day in days):
            raise InvalidSetting("days must be numbers from 0 to 6")
        clean.append({
            "on": _flag(rule["on"]), "from": minutes(rule["from"]), "to": minutes(rule["to"]),
            "days": sorted(set(days)), "profile": _choice(SOURCE_PROFILES)(rule["profile"]),
            "mains": _flag(rule["mains"])})
    return clean


def _alerts(value):
    if not isinstance(value, dict) or not value.keys() <= DEFAULTS["alerts"].keys():
        raise InvalidSetting("unknown warning")
    return {**DEFAULTS["alerts"], **{name: _flag(on) for name, on in value.items()}}


CHECKS = {
    "schedule": _schedule,
    "alerts": _alerts,
    "method": _choice(("kernel", "watch")),
    "platform": _choice(("auto", "keep", *PLATFORM_NAMES)),
    "quick": _flag,
    "charge_limit": _number(50, 95, also=(0,)),
    "charge_once": _flag,
    "fan_full": _flag,
    "board_drivers": _drivers,
    "blocked_drivers": _drivers,
    "expert": _flag,
    "fixed": _numbers(("", "performance", "efficiency", "low-power"),
                      400_000, 12_000_000),
    "overclock": _numbers(("pl1", "pl2", "steps", "uv"), 0, 1000),
    "mode": _choice(MODES),
    "ac_profile": _choice(SOURCE_PROFILES),
    "battery_profile": _choice(SOURCE_PROFILES),
    "turbo": _choice(TURBO),
    "max_percent": _number(20, 100),
    "battery_percent": _number(20, 100, also=(0,)),
    "low_percent": _number(5, 50, also=(0,)),
    "guard": _flag,
    "guard_limit": _number(60, 105, also=(0,)),
    "app_rules": _flag,
    "apps": _apps,
}


def validate(changes):
    """Checked copy of the changes. Raises InvalidSetting."""
    if not isinstance(changes, dict):
        raise InvalidSetting("settings must be an object")
    clean = {}
    for key, value in changes.items():
        if key not in CHECKS:
            raise InvalidSetting(f"unknown setting: {key}")
        try:
            clean[key] = CHECKS[key](value)
        except InvalidSetting as error:
            raise InvalidSetting(f"{key}: {error}") from None
    return clean


class SettingsStore:
    def __init__(self, path):
        self.path = Path(path)
        self.values = dict(DEFAULTS)
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        for key, value in saved.items() if isinstance(saved, dict) else ():
            try:
                self.values.update(validate({key: value}))
            except InvalidSetting:
                pass  # One bad value must not lose the others.

    def update(self, changes):
        merged = {**self.values, **validate(changes)}
        if merged != self.values:
            self._save(merged)
            self.values = merged
        return self.values

    def _save(self, values):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=".settings-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(values, stream, indent=2, ensure_ascii=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
        except BaseException:
            os.unlink(name)
            raise
