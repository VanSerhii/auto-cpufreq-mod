"""Profiles without a window, for the terminal and for servers.

    auto-cpufreq-mod --show FILE
    auto-cpufreq-mod --export FILE
    auto-cpufreq-mod --import FILE [--accept-risk]
"""
import argparse
import json
import os
import sys
import time
from gettext import gettext as _
from pathlib import Path

from gi.repository import Gio, GLib

from . import BUS_NAME, INTERFACE, OBJECT_PATH, VERSION
from .core import profiles
from .ui import language, profile_words

OPTIONS = ("--show", "--export", "--import", "--help", "-h", "--version")


class Refused(Exception):
    """What went wrong, in words for the user."""


def ask(method, params=None):
    test = os.environ.get("ACFM_BUS") == "session"
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION if test else Gio.BusType.SYSTEM)
        reply = bus.call_sync(BUS_NAME, OBJECT_PATH, INTERFACE, method, params, None,
                              Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 130_000, None)
    except GLib.Error as error:
        name = Gio.DBusError.get_remote_error(error) or ""
        if name.endswith("AccessDenied"):
            raise Refused(_("Not allowed. Run the command with sudo.")) from None
        Gio.DBusError.strip_remote_error(error)
        raise Refused(error.message) from None
    values = reply.unpack()
    return json.loads(values[0]) if values else None


def read(path):
    try:
        with open(path, "rb") as file:
            return profiles.parse(file.read(profiles.LARGEST + 1), Path(path).stem)
    except OSError as error:
        raise Refused(f"{path}: {error.strerror}") from None
    except profiles.ProfileError as problem:
        raise Refused(f"{path}: {profile_words.error(problem)}") from None


def describe(profile, found):
    """Text for the terminal: the same facts as in the window."""
    lines = [profile.name]
    if profile.note:
        lines.append(profile.note)
    made = ", ".join(filter(None, (profile.computer, profile.processor)))
    if made:
        lines.append(_("Made on: {computer}").format(computer=made))
    groups = [[c for c in found if c.state == state] for state in ("change", "same", "skip")]
    changed, same, skipped = groups
    lines.append("")
    if not changed:
        lines.append(_("Nothing changes: these settings are in force already."))
    else:
        lines.append(_("What changes: {count}").format(count=len(changed)))
        for change in changed:
            lines += [f"  {profile_words.title(change.key)}:",
                      f"      {profile_words.value(change.key, change.before)}  →  "
                      f"{profile_words.value(change.key, change.after)}"]
            if change.khz:
                lines.append(f"      {profile_words.recalculated(change)}")
            if change.risk:
                lines.append(f"      ! {profile_words.risk(change.risk)}")
    if same:
        lines.append(_("Stays as it is: {count}").format(count=len(same)))
    if skipped:
        lines.append(_("Does not fit this computer: {count}").format(count=len(skipped)))
        lines += [f"  {profile_words.title(c.key)}: {profile_words.skipped(c.reason)}"
                  for c in skipped]
    if profile.handled:
        lines.append(_("The program does this itself: {count}").format(
            count=len(profile.handled)))
        lines += [f"  {line}: {profile_words.handled(reason)}"
                  for line, reason in profile.handled]
    if profile.ignored:
        lines.append(_("Unknown lines of the file: {count}").format(count=len(profile.ignored)))
        lines += [f"  {line}" for line in profile.ignored]
    return "\n".join(lines)


def compare(path):
    profile = read(path)
    settings, facts = ask("GetSettings"), ask("GetCapabilities")
    profiles.adapt(profile, facts)
    return profile, settings, profiles.compare(settings, profile, facts, ask("GetSnapshot"))


def show(path):
    profile, _settings, found = compare(path)
    print(describe(profile, found))


def export(path):
    facts = ask("GetCapabilities")
    profile = profiles.of_settings(Path(path).stem, ask("GetSettings"),
                                   processor=facts.get("model", ""))
    try:
        profiles.write_whole(Path(path).absolute(), profiles.dump(profile).encode())
    except OSError as error:
        raise Refused(f"{path}: {error.strerror}") from None
    print(_("Saved"))


def load(path, accepted):
    profile, settings, found = compare(path)
    print(describe(profile, found))
    changes = profiles.changes(found)
    if not changes:
        return
    if not accepted:
        print("\n" + profile_words.responsibility() + "\n" + profile_words.agreement() + ".")
        if not sys.stdin.isatty():
            raise Refused(_("Nothing was changed. Without a terminal add --accept-risk."))
        # The word stays the same in every language, so that it can be explained in help.
        if input(_("Type yes to agree:") + " ").strip().lower() != "yes":
            raise Refused(_("Nothing was changed."))
    folder = Path(GLib.get_user_config_dir(), "auto-cpufreq-mod")
    backup = profiles.Library(folder).free(time.strftime("before-%Y%m%d-%H%M%S"))
    profiles.write_whole(backup, profiles.dump(
        profiles.of_settings(backup.stem, settings)).encode())
    ask("UpdateSettings", GLib.Variant("(s)", (json.dumps(changes),)))
    print("\n" + _("Done. The settings before are here: {path}").format(path=backup))


def main(args):
    language.use("system")
    parser = argparse.ArgumentParser(
        prog="auto-cpufreq-mod", description=_("Without options the window opens."))
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--accept-risk", action="store_true", help=_(
        "take the responsibility for a profile without being asked"))
    what = parser.add_mutually_exclusive_group()
    what.add_argument("--show", metavar=_("FILE"), help=_(
        "show what a profile would change, and change nothing"))
    what.add_argument("--export", metavar=_("FILE"), help=_(
        "save the present settings as a profile"))
    what.add_argument("--import", metavar=_("FILE"), dest="load", help=_(
        "use a profile, after a comparison and your consent"))
    chosen = parser.parse_args(args)
    try:
        if chosen.show:
            show(chosen.show)
        elif chosen.export:
            export(chosen.export)
        elif chosen.load:
            load(chosen.load, chosen.accept_risk)
    except Refused as error:
        print(error, file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print()
        return 1
    return 0
