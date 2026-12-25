"""Problem report for GitHub. No GTK in here.

Nothing personal may get in, so every text is cleaned before it is shown. The
program never sends anything: the user reads the report and sends it on GitHub.
"""
import os
import platform
import pwd
import re
import socket
import subprocess
import sys
import time
import traceback
import urllib.parse

from .. import VERSION
from ..hw.board import computer
from ..hw.sysfs import Sysfs
from ..hw.wiring import layout
from .updates import REPO

UNIT = "auto-cpufreq-mod.service"
LONGEST_URL = 5000  # GitHub refuses longer addresses.
# Folders that never tell anything about a person.
SYSTEM = "usr|etc|dev|proc|sys|boot|lib|lib64|bin|sbin|opt|snap|var/lib|var/log|run/systemd"
RULES = (
    (r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<email>"),
    (r"(?i)\b(serial|token|password|secret|key)(\s*[:=]\s*)\S+", r"\1\2<hidden>"),
    (r"(https?://[^\s/'\"]+)[^\s'\"]*", r"\1/…"),
    (r"~/[^\n'\"<>|:;,)\]]*", "<path>"),
    (rf"(?<![\w.~:/<])/(?!(?:{SYSTEM})(?:/|\b))\w[^\n'\"<>|:;,)\]]*", "<path>"),
    (r"\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b", "<mac>"),
    (r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b", "<uuid>"),
    (r"\b(?:[0-9a-fA-F]{1,4}:){3,7}[0-9a-fA-F]{1,4}\b", "<ip>"),
    (r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "<ip>"),
)


def personal():
    """Words that point to this user or computer."""
    user = pwd.getpwuid(os.getuid())
    full = user.pw_gecos.split(",")[0]
    return user.pw_dir, [full, *full.split(), user.pw_name, socket.gethostname()]


def clean(text, about=None):
    home, names = about or personal()
    if len(home) > 1:
        text = text.replace(home, "~")
    for pattern, new in RULES:
        text = re.sub(pattern, new, text)
    for name in names:
        if len(name) > 2 and name.lower() not in ("root", "localhost", "ubuntu"):
            text = re.sub(rf"(?i)(?<!\w){re.escape(name)}(?!\w)", "<name>", text)
    return text


def errors_file():
    state = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(state, "auto-cpufreq-mod", "errors.log")


def remember_errors():
    """Errors of the window go to a file as well, for a later report."""
    before = sys.excepthook

    def hook(kind, error, trace):
        try:
            path = errors_file()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            mode = "a" if (os.path.exists(path) and os.path.getsize(path) < 100_000) else "w"
            with open(path, mode, encoding="utf-8") as file:
                file.write(time.strftime("=== %Y-%m-%d %H:%M:%S\n"))
                file.writelines(traceback.format_exception(kind, error, trace))
        except OSError:
            pass  # The report is only a help; it must not cause new trouble.
        before(kind, error, trace)

    sys.excepthook = hook


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return file.read().strip()
    except OSError:
        return ""


def board_inputs(fs):
    """The raw numbers of the board's sensor chip, for adding new boards."""
    lines = []
    for chip in fs.glob("/sys/class/hwmon/hwmon*"):
        if not fs.glob(f"{chip}/in[0-9]*_input") or not fs.glob(f"{chip}/fan*_input"):
            continue
        found = [(re.sub(r"\D", "", p.rsplit("/", 1)[1]), p) for p in
                 fs.glob(f"{chip}/in[0-9]*_input") + fs.glob(f"{chip}/fan*_input")]
        readings = []
        for number, path in sorted(found, key=lambda f: ("fan" in f[1], int(f[0]))):
            stem = path.rsplit("/", 1)[1].removesuffix("_input")
            label = fs.read(f"{chip}/{stem}_label", "")
            readings.append(f"{stem}={fs.read(path, '?')}" + (f" ({label})" if label else ""))
        lines += [f"Chip {fs.read(f'{chip}/name', '?')}, board "
                  f"{fs.read('/sys/class/dmi/id/board_vendor', '?')} "
                  f"{fs.read('/sys/class/dmi/id/board_name', '?')}, "
                  f"names {'known' if layout(fs, chip) else 'unknown'}",
                  ", ".join(readings)]
    return lines


def _system():
    name = re.search(r'(?m)^PRETTY_NAME="?([^"\n]*)', _read("/etc/os-release"))
    dmi = computer(_read)
    bios = " ".join(filter(None, (
        _read(f"/sys/class/dmi/id/{n}") for n in ("bios_version", "bios_date"))))
    return [f"System: {name[1] if name else platform.system()}",
            f"Kernel: {platform.release()} {platform.machine()}",
            f"Desktop: {os.environ.get('XDG_CURRENT_DESKTOP', '?')}, "
            f"{os.environ.get('XDG_SESSION_TYPE', '?')}",
            f"Computer: {dmi or '?'}, BIOS {bios or '?'}"]


def _battery(found):
    """Without the serial number: a report may be public."""
    say = lambda key, digits=1: "?" if found[key] is None else f"{found[key]:.{digits}f}"
    return (f"Battery {found['name']}: {found['status']} {found['percent']} %, "
            f"{say('watts')} W, {say('volts', 2)} V (design {say('volts_design', 2)}), "
            f"{say('energy')} of {say('energy_full')} Wh (new {say('energy_design')}), "
            f"{found['chemistry'] or '?'}, cells {found['cells']}x{found['beside']}, "
            f"{'built in' if found['built_in'] else 'removable'} "
            f"({found['built_in_source'] or 'guess'}), cycles {found['cycles']}, "
            f"made {found['made'] or '?'}")


def _service_log():
    try:
        return subprocess.run(
            ["journalctl", "-u", UNIT, "-n", "20", "-o", "short-iso", "--no-hostname",
             "--no-pager", "-q"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def collect(facts, snapshot, extra=()):
    lines = [f"auto-cpufreq mod {VERSION}, problem report",
             time.strftime("Created: %Y-%m-%d %H:%M"), "", "== System ==", *_system(), *extra]
    if facts:
        offer = facts["overclock"]
        lines += ["", "== Processor ==",
                  f"Model: {facts['model']}, family {facts['family']}",
                  f"Cores and threads: {facts['cores']} / {facts['threads']}",
                  f"Driver: {facts['driver'] or 'none'}, {facts['control']}",
                  f"Range: {facts['min_khz'] // 1000}-{facts['max_khz'] // 1000} MHz, "
                  f"base {facts['base_khz'] // 1000} MHz",
                  f"Temperature: {facts['temp_source'] or 'no sensor'}, "
                  f"critical {facts['temp_critical']}",
                  f"Power: {'yes' if facts['has_power'] else 'no'}, "
                  f"limit {facts['power_limit']}, made for {facts['power_typical']}",
                  f"Platform profile: {' '.join(facts['platform']) or 'none'}; "
                  f"fan: {'yes' if facts['has_fan'] else 'no'}; "
                  f"charge limit: {facts['charge'] or 'none'}",
                  f"Controller: {facts.get('fan_source', '?')}",
                  f"Sensors: {', '.join(facts['sensor_chips']) or 'none'}",
                  "Board: " + " ".join(Sysfs().read(f"/sys/class/dmi/id/board_{name}", "?")
                                       for name in ("vendor", "name")),
                  f"Multiplier: {offer['ratio_reason'] or 'open'}; power limits: "
                  f"{offer['power_reason'] or 'open'}; voltage: "
                  f"{offer['volts_reason'] or 'open'}", *board_inputs(Sysfs())]
    if snapshot:
        cpu, expert = snapshot["cpu"], snapshot["expert"]
        lines += ["", "== Now ==",
                  f"Mode: {snapshot['mode']}, {snapshot['profile']} ({snapshot['reason']})",
                  f"Governor: {cpu['governor']}, EPP {cpu['epp'] or '-'}, turbo {cpu['turbo']}, "
                  f"limit {cpu['limit_khz'] // 1000} MHz",
                  f"Guard: {'on' if snapshot['guard']['enabled'] else 'off'} at "
                  f"{snapshot['guard']['limit']}, active {snapshot['guard']['active']}",
                  f"Platform profile now: {snapshot['platform']['now']}, "
                  f"fan {snapshot['sample']['fan']}, "
                  f"{snapshot['sample'].get('fan_percent')} %",
                  *(_battery(b) for b in snapshot["sample"]["batteries"]),
                  f"Expert: {expert['overclock'] or 'stock'} {expert['pause']}"]
        if snapshot["conflicts"]:
            lines.append(f"Other programs: {', '.join(snapshot['conflicts'])}")
        if snapshot["problems"]:
            lines += ["", "== Not accepted by the system ==", *snapshot["problems"][:12]]
    log = _service_log()
    if log:
        lines += ["", "== Service log ==", log]
    errors = _read(errors_file())
    if errors:
        lines += ["", "== Errors of the window ==", errors[-4000:]]
    return clean("\n".join(lines))


def issue_url(report, note=""):
    """(address of a new issue with this text, True if the text had to be cut)"""
    text = (note.strip() + "\n\n" if note.strip() else "") + "```\n" + report + "\n```"
    base = f"https://github.com/{REPO}/issues/new?"
    make = lambda body: base + urllib.parse.urlencode(
        {"title": f"Problem report: {VERSION}", "body": body}, quote_via=urllib.parse.quote)
    url, cut = make(text), False
    while len(url) > LONGEST_URL:
        cut = True
        text = text[:int(len(text) * 0.85)].rsplit("\n", 1)[0]
        url = make(text + "\n…\n```\n")
    return url, cut
