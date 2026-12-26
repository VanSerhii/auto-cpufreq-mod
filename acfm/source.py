"""The program among the updates of Ubuntu: a source of packages for apt.

Every release on GitHub holds a small repository, signed with the key of the project. As
root, through pkexec: source.py on|off
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

KEY = Path("/usr/share/keyrings/auto-cpufreq-mod.asc")  # Only in packages of a release
TEMPLATE = Path("/usr/share/auto-cpufreq-mod/auto-cpufreq-mod.sources")
ACTIVE = Path("/etc/apt/sources.list.d/auto-cpufreq-mod.sources")
HELPER = "/usr/libexec/auto-cpufreq-mod-source"


def offered():
    return KEY.exists() and TEMPLATE.exists() and os.path.exists(HELPER)


def is_on(path=ACTIVE):
    """An upgrade of Ubuntu to its next release adds "Enabled: no"."""
    try:
        lines = path.read_text().lower().split("\n")
    except OSError:
        return False
    return not any(line.replace(" ", "") == "enabled:no" for line in lines)


def ask():
    """Reads only this source, so that a fault elsewhere does not matter here."""
    return subprocess.run(
        ["apt-get", "update", "-qq", "--error-on=any", "-o", "DPkg::Lock::Timeout=60",
         "-o", f"Dir::Etc::SourceList={ACTIVE}", "-o", "Dir::Etc::SourceParts=-",
         "-o", "APT::Get::List-Cleanup=0"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def main(state=""):
    os.environ["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin"
    os.umask(0o022)
    if state == "off":
        ACTIVE.unlink(missing_ok=True)
        return 0
    if state != "on" or not offered():
        print("Use: on or off", file=sys.stderr)
        return 2
    shutil.copyfile(TEMPLATE, ACTIVE)
    result = ask()
    if result.returncode:
        ACTIVE.unlink()  # Or every update of the computer would complain.
        print(result.stdout.strip())
    return result.returncode
