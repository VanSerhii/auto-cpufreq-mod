"""Profiles: settings in a file that can be kept, moved to another computer, and shared.

A profile is a TOML file with comments, so that anyone can read it before using it
and change it in a text editor. It may leave settings out; those stay as they are.
What could harm another processor is never part of it: overclocking, undervolting,
fixed frequencies.
"""
import configparser
import hashlib
import json
import os
import re
import tempfile
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .. import VERSION
from ..hw.platform import NAMES as PLATFORM_NAMES
from .settings import DEFAULTS, InvalidSetting, validate

FORMAT = 1
SUFFIX = ".acfm"
LARGEST = 64 * 1024
NAME_LENGTH, NOTE_LENGTH = 60, 400
SLOW = 50  # Percent. Below this people notice it everywhere.
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

# (section, name in the file, setting, comment). Also the order of the comparison.
LINES = (
    ("modes", "mode", "mode", "auto, power-saver, balanced or performance"),
    ("modes", "on_mains", "ac_profile", "For auto: power-saver, balanced or performance"),
    ("modes", "on_battery", "battery_profile", ""),
    ("modes", "saver_below", "low_percent",
     "Power Saver at this charge or less, 5 to 50 percent; 0 = never"),
    ("speed", "turbo", "turbo", "auto, on or off"),
    ("speed", "highest_percent", "max_percent", "Highest frequency, 20 to 100 percent"),
    ("speed", "highest_percent_on_battery", "battery_percent",
     "The same on battery, 20 to 100; 0 = as above"),
    ("speed", "turbo_control", "method",
     "Who decides about turbo: kernel (the processor) or watch (the program)"),
    ("speed", "maker_mode", "platform",
     "Cooling mode of the maker: auto, keep, or a name such as quiet"),
    ("speed", "quick_reaction", "quick", "Faster after waiting, only on mains"),
    ("guard", "enabled", "guard", "Lowers the frequency when the processor is too hot"),
    ("guard", "limit", "guard_limit", "Degrees Celsius, 60 to 105; 0 = the program chooses"),
    ("programs", "watch", "app_rules", "Performance while one of these programs runs"),
    ("programs", "names", "apps", ""),
    ("battery", "charge_limit", "charge_limit", "Percent, 50 to 95; 0 = charge fully"),
)
PORTABLE = (*(line[2] for line in LINES), "schedule", "alerts")
# What a person can leave out when saving a profile.
PARTS = {
    "modes": ("mode", "ac_profile", "battery_profile", "low_percent"),
    "speed": ("turbo", "max_percent", "battery_percent", "method", "platform", "quick"),
    "guard": ("guard", "guard_limit"),
    "programs": ("app_rules", "apps"),
    "schedule": ("schedule",),
    "battery": ("charge_limit",),
    "alerts": ("alerts",),
}
ALERTS = {"too_hot": "hot", "fan_stopped": "fan", "fast_drain": "drain"}
RULE = {"on", "from", "to", "days", "mode", "only_on_mains"}


class ProfileError(ValueError):
    """kind: "large", "text", "unknown", "newer", "value" or "empty"."""

    def __init__(self, kind, detail=""):
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind, self.detail = kind, detail


@dataclass
class Profile:
    name: str
    values: dict
    note: str = ""
    computer: str = ""
    processor: str = ""
    program: str = ""
    ignored: list = field(default_factory=list)  # Lines that mean nothing here.
    foreign_format: bool = False  # Made from a file of auto-cpufreq.
    # Only from there: (line, why the program does this itself), and limits in kHz
    # {"charger" or "battery": kHz}, which adapt() turns into percent.
    handled: list = field(default_factory=list)
    khz: dict = field(default_factory=dict)
    from_khz: dict = field(default_factory=dict)  # {setting: kHz of the file}


def plain(text, longest):
    """One line without control characters."""
    text = "".join(c if c.isprintable() else " " for c in str(text))
    return " ".join(text.split())[:longest]


# ---- writing ----------------------------------------------------------

def _value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    # A JSON text is a valid TOML text, except for this one character.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")


def _clock(minute):
    return f"{minute // 60:02}:{minute % 60:02}"


def dump(profile):
    values = validate({k: v for k, v in profile.values.items() if k in PORTABLE})
    lines = [
        "# A profile of auto-cpufreq mod: https://github.com/VanSerhii/auto-cpufreq-mod",
        "# Open it with the program, or: auto-cpufreq-mod --import FILE",
        "# A setting without a line stays as it is.", ""]
    if values.get("schedule") == []:
        lines += ["schedule = []", ""]
    lines += ["[profile]", f"format = {FORMAT}"]
    for name, text in (("name", profile.name), ("note", profile.note),
                       ("computer", profile.computer), ("processor", profile.processor),
                       ("program", profile.program or VERSION)):
        if text:
            lines.append(f"{name} = {_value(plain(text, NOTE_LENGTH))}")
    section = None
    for title, name, key, comment in LINES:
        if key not in values:
            continue
        if title != section:
            lines += ["", f"[{title}]"]
            section = title
        if comment:
            lines.append(f"# {comment}")
        lines.append(f"{name} = {_value(values[key])}")
    if "alerts" in values:
        lines += ["", "[warnings]"]
        lines += [f"{name} = {_value(values['alerts'][key])}" for name, key in ALERTS.items()]
    for rule in values.get("schedule", ()):
        lines += ["", "[[schedule]]", f"on = {_value(rule['on'])}",
                  f'from = "{_clock(rule["from"])}"', f'to = "{_clock(rule["to"])}"',
                  f"days = {_value([DAYS[d] for d in rule['days']])}",
                  f"mode = {_value(rule['profile'])}",
                  f"only_on_mains = {_value(rule['mains'])}"]
    return "\n".join(lines) + "\n"


# ---- reading ----------------------------------------------------------

def _minute(text):
    found = re.fullmatch(r"(\d\d?):(\d\d)", text) if isinstance(text, str) else None
    if not found or int(found[1]) > 23 or int(found[2]) > 59:
        raise ProfileError("value", "schedule: from, to")
    return int(found[1]) * 60 + int(found[2])


def _rule(rule, ignored):
    if not isinstance(rule, dict) or not {"from", "to", "mode"} <= rule.keys():
        raise ProfileError("value", "schedule")
    days = rule.get("days", list(DAYS))
    if not isinstance(days, list) or not all(day in DAYS for day in days):
        raise ProfileError("value", "schedule: days")
    ignored += [f"schedule: {name}" for name in rule.keys() - RULE]
    return {"on": rule.get("on", True), "from": _minute(rule["from"]),
            "to": _minute(rule["to"]), "days": [DAYS.index(day) for day in days],
            "profile": rule["mode"], "mains": rule.get("only_on_mains", False)}


def parse(data, name=""):
    """A checked Profile from the bytes of a file. Raises ProfileError."""
    if len(data) > LARGEST:
        raise ProfileError("large")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ProfileError("text") from None
    try:
        content = tomllib.loads(text)
    except (tomllib.TOMLDecodeError, RecursionError):
        content = None
    if content is None or "profile" not in content:
        other = _auto_cpufreq(text, name)
        if other:
            return other
        raise ProfileError("unknown")
    about = content.pop("profile")
    if not isinstance(about, dict) or type(about.get("format")) is not int:
        raise ProfileError("unknown")
    if about["format"] > FORMAT:
        raise ProfileError("newer")
    changes, ignored = {}, []
    for title, short, key, _comment in LINES:
        part = content.get(title, {})
        if isinstance(part, dict) and short in part:
            changes[key] = part.pop(short)
    warnings = content.get("warnings", {})
    if isinstance(warnings, dict) and warnings:
        changes["alerts"] = {key: warnings.pop(short) for short, key in ALERTS.items()
                             if short in warnings}
    if "schedule" in content:
        rules = content.pop("schedule")
        if not isinstance(rules, list):
            raise ProfileError("value", "schedule")
        changes["schedule"] = [_rule(rule, ignored) for rule in rules]
    for title, part in content.items():
        ignored += [f"{title}.{key}" for key in part] if isinstance(part, dict) else [title]
    return Profile(
        plain(about.get("name", "") or name, NAME_LENGTH), _checked(changes),
        plain(about.get("note", ""), NOTE_LENGTH), plain(about.get("computer", ""), 80),
        plain(about.get("processor", ""), 80), plain(about.get("program", ""), 20),
        sorted(plain(line, 60) for line in ignored)[:40])


def _checked(changes):
    if not changes:
        raise ProfileError("empty")
    try:
        return validate(changes)
    except (InvalidSetting, TypeError) as error:
        names = {line[2]: f"{line[0]}.{line[1]}" for line in LINES}
        key, _colon, rest = str(error).partition(": ")
        raise ProfileError("value", f"{names.get(key, key)}: {rest}") from None


# The words of auto-cpufreq for the energy preference of the processor.
ENERGY = {"power": "power-saver", "balance_power": "power-saver",
          "balance_performance": "balanced", "default": "balanced",
          "performance": "performance"}
GOVERNOR = {"performance": "performance", "schedutil": "balanced", "ondemand": "balanced",
            "powersave": "balanced", "conservative": "power-saver"}


# Lines that need no setting here, and why.
HANDLED = {"scaling_min_freq": "minimum", "start_threshold": "automatic",
           "battery_device": "automatic", "energy_perf_bias": "by-mode",
           "hwp_dynamic_boost": "mains-only", "enforce_platform_profile": "fn-key"}
YES, NO = ("true", "yes", "on", "1"), ("false", "no", "off", "0")


def _bias(text):
    """The mode for an EPB value: a word, or 0 (fast) to 15 (frugal)."""
    if text and text.isdigit() and int(text) <= 15:
        return "performance" if int(text) < 4 else "balanced" if int(text) < 8 else "power-saver"
    return ENERGY.get(text)


def _auto_cpufreq(text, name):
    """The settings of auto-cpufreq.conf in our words, or None if it is no such file."""
    reader = configparser.ConfigParser(interpolation=None, strict=False,
                                       inline_comment_prefixes=("#", ";"))
    try:
        reader.read_string(text)
    except configparser.Error:
        return None
    parts = {title: dict(reader[title]) for title in ("charger", "battery")
             if reader.has_section(title)}
    if not any(key in part for part in parts.values() for key in (
            "governor", "turbo", "energy_performance_preference", "scaling_max_freq")):
        return None
    values, khz, used = {}, {}, set()

    def take(title, key, known=lambda _value: True):
        """The value, if it is one that means something."""
        value = parts.get(title, {}).get(key, "").strip().lower()
        if not value or not known(value):
            return None
        used.add((title, key))
        return value

    for title, key in (("charger", "ac_profile"), ("battery", "battery_profile")):
        energy = take(title, "energy_performance_preference", ENERGY.__contains__)
        governor = take(title, "governor", GOVERNOR.__contains__)
        bias = None if energy or governor else take(title, "energy_perf_bias", _bias)
        found = ENERGY.get(energy) or GOVERNOR.get(governor) or _bias(bias)
        if governor == "performance":  # The kernel then ignores the preference.
            found = "performance"
        if found:
            values["mode"], values[key] = "auto", found
        limit = take(title, "scaling_max_freq", lambda v: v.isdigit() and 0 < int(v) < 10**8)
        if limit:
            khz[title] = int(limit)
    kinds = {take(title, "turbo", ("always", "auto", "never").__contains__)
             for title in parts} - {None}
    if kinds:
        values["turbo"] = {("never",): "off", ("always",): "on"}.get(tuple(kinds), "auto")
        if "auto" in kinds:
            values["method"] = "watch"
    if take("battery", "enable_thresholds", (*YES, *NO).__contains__) in YES:
        stop = take("battery", "stop_threshold", lambda v: v.isdigit() and (
            50 <= int(v) <= 95 or int(v) == 100))
        if stop:
            values["charge_limit"] = int(stop) % 100
    boost = take("charger", "hwp_dynamic_boost", (*YES, *NO).__contains__)
    if boost:
        values["quick"] = boost in YES
    maker = [take(title, "platform_profile", PLATFORM_NAMES.__contains__) for title in parts]
    if any(maker):  # One for both, or it follows the mode, as it does there.
        values["platform"] = maker[0] if len(set(maker)) == 1 and len(parts) == 2 else "auto"
    left = [(title, key) for title, part in parts.items() for key in part
            if (title, key) not in used]
    handled = [(f"{title}.{key}", HANDLED[key]) for title, key in left if key in HANDLED]
    if reader.has_section("power_supply_ignore_list"):
        handled.append(("power_supply_ignore_list", "automatic"))
    if not values and not khz:
        raise ProfileError("empty")
    return Profile(
        plain(name or "auto-cpufreq", NAME_LENGTH), validate(values), foreign_format=True,
        ignored=sorted(plain(f"{title}.{key}", 60) for title, key in left
                       if key not in HANDLED)[:40], handled=sorted(handled), khz=khz)


def adapt(profile, facts):
    """Turns limits in kHz into percent of this processor. A lower limit can only
    slow the processor down and cool it, so this is safe on any computer."""
    if not profile.khz:
        return profile
    highest = facts.get("max_khz")
    if not highest or facts.get("control") == "none":
        profile.handled += [(f"{title}.scaling_max_freq", "no-limits") for title in profile.khz]
        profile.khz = {}
        return profile
    percent = {title: max(20, min(100, round(100 * khz / highest)))
               for title, khz in profile.khz.items()}
    mains, battery = percent.get("charger", 100), percent.get("battery", 100)
    profile.values = {**profile.values, "max_percent": mains,
                      "battery_percent": 0 if battery == mains else battery}
    if "charger" in percent:
        profile.from_khz["max_percent"] = profile.khz["charger"]
    if "battery" in percent and battery != mains:
        profile.from_khz["battery_percent"] = profile.khz["battery"]
    profile.khz = {}
    return profile


# ---- comparing --------------------------------------------------------

@dataclass
class Change:
    key: str
    before: object
    after: object
    state: str = "change"  # or "same", or "skip"
    reason: str = ""       # Why it is skipped.
    risk: str = ""
    khz: int = 0           # The value of the file that this one was made from.


def compare(settings, profile, facts, snapshot=None):
    """What would happen to each setting of the profile on this computer."""
    found = [_compare(key, settings[key], profile.values[key], facts, snapshot or {})
             for key in PORTABLE if key in profile.values]
    for change in found:
        change.khz = profile.from_khz.get(change.key, 0)
    return found


def _compare(key, before, after, facts, snapshot):
    change = Change(key, before, after)
    critical = facts.get("temp_critical")
    if key == "charge_limit" and not facts.get("charge"):
        change.reason = "no-charge-limit"
    elif key in ("battery_percent", "low_percent") and not facts.get("laptop"):
        change.reason = "no-battery"
    elif key in ("turbo", "method") and not facts.get("has_turbo"):
        change.reason = "no-turbo"
    elif key == "platform" and after not in ("auto", "keep", *facts.get("platform", ())):
        change.reason = "no-maker-mode"
    elif key == "guard_limit" and after and critical and after >= critical:
        change.reason = "above-critical"
    if before == after:
        change.state = "same"
    elif change.reason:
        change.state = "skip"
    if change.state == "change":
        limit = snapshot.get("guard", {}).get("limit")
        if key == "guard" and not after:
            change.risk = "guard-off"
        elif key == "guard_limit" and after and limit and after > limit:
            change.risk = "guard-later"
        elif key == "alerts" and before["hot"] and not after["hot"]:
            change.risk = "no-warning"
        elif key in ("max_percent", "battery_percent") and 0 < after < SLOW and (
                after < (before or 100)):
            change.risk = "slow"
    return change


def changes(found):
    """For UpdateSettings: only what differs and works here."""
    return {c.key: c.after for c in found if c.state == "change"}


def is_active(settings, profile, facts):
    found = compare(settings, profile, facts)
    return any(c.state == "same" for c in found) and not changes(found)


def after(settings, found):
    """All settings as they would be."""
    return {**settings, **changes(found)}


def of_settings(name, settings, parts=PARTS, note="", computer="", processor=""):
    keys = [key for part in parts for key in PARTS[part]]
    return Profile(plain(name, NAME_LENGTH), {k: settings[k] for k in PORTABLE if k in keys},
                   plain(note, NOTE_LENGTH), computer, processor, VERSION)


def ready_made():
    """{id: values}. Partial on purpose: they leave the thermal guard alone."""
    return {
        "quiet": {"mode": "auto", "ac_profile": "power-saver",
                  "battery_profile": "power-saver", "turbo": "off", "platform": "auto"},
        "games": {"mode": "auto", "ac_profile": "performance", "battery_profile": "balanced",
                  "turbo": "auto", "max_percent": 100, "platform": "auto", "quick": True},
        "road": {"mode": "auto", "ac_profile": "balanced", "battery_profile": "power-saver",
                 "turbo": "auto", "max_percent": 100, "battery_percent": 70, "platform": "auto"},
    }


# ---- the list of this user --------------------------------------------

@dataclass
class Entry:
    profile: Profile
    path: Path = None
    origin: str = "own"  # "own", "foreign", "changed" outside the program, or "ready"
    accepted: bool = True  # Whether the user has taken the responsibility.
    id: str = ""


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def write_whole(path, data):
    """Never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".new-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.chmod(name, 0o644)
        os.replace(name, path)
    except BaseException:
        os.unlink(name)
        raise


def file_name(name):
    """The name without characters that some systems refuse."""
    clean = re.sub(r'[\x00-\x1f/\\:*?"<>|]+', " ", name)
    return (" ".join(clean.split()).strip(". ") or "profile")[:60]


class Library:
    def __init__(self, folder, clock=time.time):
        self.folder, self.clock = Path(folder), clock
        self.index_path = self.folder / "index.json"
        self.previous_path = self.folder / "previous"

    def _index(self):
        try:
            index = json.loads(self.index_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {k: v for k, v in index.items() if isinstance(v, dict)} if (
            isinstance(index, dict)) else {}

    def _remember(self, name, **facts):
        index = {k: v for k, v in self._index().items() if (self.folder / k).exists()}
        index[name] = {**index.get(name, {}), **facts}
        write_whole(self.index_path, json.dumps(index, indent=2).encode())

    def entries(self):
        index, found = self._index(), []
        for path in sorted(self.folder.glob(f"*{SUFFIX}"), key=lambda p: p.name.lower()):
            try:
                data = path.read_bytes()
                profile = parse(data, path.stem)
            except (OSError, ProfileError):
                continue  # Somebody has put or changed it there by hand.
            known, digest = index.get(path.name, {}), _digest(data)
            own = known.get("own") is True
            same = known.get("digest") == digest
            origin = "own" if own and same else "changed" if own else "foreign"
            found.append(Entry(profile, path, origin, origin == "own" or (
                known.get("accepted") == digest)))
        return found

    def free(self, name):
        base, number = file_name(name), 1
        path = self.folder / f"{base}{SUFFIX}"
        while path.exists():
            number += 1
            path = self.folder / f"{base} {number}{SUFFIX}"
        return path

    def add(self, profile, own):
        data = dump(profile).encode()
        for entry in self.entries():  # The same file twice is one profile.
            if not own and entry.origin == "foreign" and entry.path.read_bytes() == data:
                return entry
        path = self.free(profile.name)
        write_whole(path, data)
        self._remember(path.name, own=own, digest=_digest(data))
        return next(e for e in self.entries() if e.path == path)

    def accept(self, entry):
        """The user has confirmed the responsibility for exactly this content."""
        self._remember(entry.path.name, accepted=_digest(entry.path.read_bytes()),
                       accepted_at=int(self.clock()))
        entry.accepted = True

    @staticmethod
    def remove(entry):
        entry.path.unlink(missing_ok=True)

    def keep_previous(self, settings):
        write_whole(self.previous_path, dump(of_settings("previous", settings)).encode())

    def previous(self):
        try:
            return parse(self.previous_path.read_bytes())
        except (OSError, ProfileError):
            return None


assert set(PORTABLE) == {k for keys in PARTS.values() for k in keys} <= DEFAULTS.keys()
