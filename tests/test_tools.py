import os
import subprocess
import sys
import time

from acfm import burn
from acfm.core.history import History
from acfm.core.processes import ProcessList
from acfm.hw.sysfs import Sysfs
from machines import put


def stat(pid, name, ticks, started=50):
    return f"{pid} ({name}) S " + " ".join(["0"] * 10) + (
        f" {ticks} 0 0 0 0 0 1 0 {started} 0 256 0")


def test_busiest_programs(tmp_path):
    put(tmp_path, "proc/stat", "cpu 100 0 0 900 0 0 0 0")
    put(tmp_path, "proc/10/stat", stat(10, "quiet", 5))
    put(tmp_path, "proc/11/stat", stat(11, "odd) (name", 5))
    processes = ProcessList(Sysfs(tmp_path))
    assert processes.busiest() == []
    put(tmp_path, "proc/stat", "cpu 200 0 0 1000 0 0 0 0")
    put(tmp_path, "proc/11/stat", stat(11, "odd) (name", 55))
    # The number 10 now belongs to a new program: its old count must not matter.
    put(tmp_path, "proc/10/stat", stat(10, "new", 99, started=70))
    found = processes.busiest()
    assert [(p["name"], p["percent"], p["own"]) for p in found] == [
        ("odd) (name", 25.0, True)]


def test_end_checks_that_it_is_the_same_program():
    child = subprocess.Popen(["sleep", "60"])
    processes = ProcessList()
    started = processes._stat(child.pid)[2]
    assert processes.end(child.pid, started + 1) is False
    assert child.poll() is None
    assert processes.end(child.pid, started) is True
    assert child.wait(5) == -15


def test_load_stops_at_the_deadline():
    child = subprocess.Popen([sys.executable, burn.__file__, "0.3", str(os.getpid())])
    assert child.wait(5) == 0


def test_load_stops_when_the_window_dies(tmp_path):
    code = ("import os, subprocess, sys; p = subprocess.Popen([sys.executable, "
            f"{burn.__file__!r}, '60', str(os.getpid())]); print(p.pid, flush=True); "
            "import time; time.sleep(0.5); os._exit(1)")
    out = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE,
                         text=True, timeout=20)
    pid = int(out.stdout)
    for _ in range(30):
        state = Sysfs().read(f"/proc/{pid}/stat")
        if state is None or ") Z" in state:
            return
        time.sleep(0.1)
    os.kill(pid, 9)
    raise AssertionError("The load kept running")


def test_history():
    history = History()
    for number, heat in enumerate((40, None, 60)):
        history.add({"mode": "auto", "profile": "balanced", "sample": {
            "temperature": heat, "power": None, "load": 5.0,
            "core_khz": {"0": 1000000, "1": 3000000}}}, now=number + 1)
    assert history.summary("temperature") == (40, 50, 60)
    assert history.summary("temperature", since=3) == (60, 60, 60)
    assert history.summary("power") is None
    lines = history.to_csv().splitlines()
    assert len(lines) == 4 and lines[1].endswith("40.0,,5.0,2000.0,3000.0")


def test_long_names_are_whole(tmp_path):
    put(tmp_path, "proc/7/cmdline", "/usr/bin/python3\0/usr/bin/auto-cpufreq-mod\0")
    processes = ProcessList(Sysfs(tmp_path))
    assert processes._full_name("/proc/7", "auto-cpufreq-mo") == "auto-cpufreq-mod"
    assert processes._full_name("/proc/7", "a-stranger-here") == "a-stranger-here"
    assert processes._full_name("/proc/7", "bash") == "bash"
