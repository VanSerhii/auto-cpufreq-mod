"""Which programs use the electricity.

Linux keeps the used processor time of every program with all its processes in
its control group. The watts of the processor above its rest are shared out by
that time. This is an estimate: screen, disk and graphics card are not in it.
Names of programs are never written to the disk.
"""
import re

ROOT = "/sys/fs/cgroup"
FOLDERS = ("user.slice/user-*.slice/user@*.service/app.slice/*",
           "user.slice/user-*.slice/user@*.service/session.slice/*",
           "user.slice/user-*.slice/user@*.service/background.slice/*",
           "user.slice/user-*.slice/session-*.scope", "system.slice/*")
LONG = re.compile(r"[-_]([0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}|[0-9a-f]{32,64})$")
SECONDS = 10
GAP = 60  # After a longer pause the computer slept.


def program_of(unit):
    """The id of the program: 'app-gnome-google\\x2dchrome-42.scope' → 'google-chrome'."""
    name = re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), unit)
    name = re.sub(r"\.(scope|service|slice)$", "", name)
    if name.startswith("snap."):
        parts = name.split(".")
        command = LONG.sub("", ".".join(parts[2:]))
        return f"{parts[1]}_{command}" if command else parts[1]
    name = re.sub(r"@(autostart|\d+|[0-9a-f]{32})?$", "", name)
    name = re.sub(r"^(app-)?dbus-:[\d.]+-", "", name)
    if name.startswith("app-"):
        name = re.sub(r"-\d+$", "", name[4:])
        name = re.sub(r"^(gnome|flatpak|launcher|KDE|kde)-", "", name)
    if name.startswith("session-"):
        return "session"
    name = LONG.sub("", name).split("@")[0]
    return "terminal" if name in ("vte-spawn", "ptyxis-spawn") else name


class Programs:
    def __init__(self, fs, clock):
        self.fs, self.clock = fs, clock
        self._used, self._all, self._at = {}, None, None
        self._watts, self._watts_time = 0.0, 0.0
        self._rest = None  # (load, watts) of the quietest moment so far.
        self.on_ac, self.found, self.seconds = None, {}, 0.0
        self.now = {"package": None, "rest": None, "draw": None}

    def _usage(self, path):
        for line in (self.fs.read(path) or "").splitlines():
            if line.startswith("usage_usec "):
                return int(line.split()[1])
        return None

    def _all_used(self):
        """Busy microseconds of the whole processor."""
        line = (self.fs.read("/proc/stat", "") or "").partition("\n")[0]
        ticks = [int(x) for x in line.split()[1:9]]
        return 10_000 * (sum(ticks) - sum(ticks[3:5])) if len(ticks) == 8 else None

    def _measure(self):
        used = {}
        for folder in FOLDERS:
            for path in self.fs.glob(f"{ROOT}/{folder}/cpu.stat"):
                usage = self._usage(path)
                if usage is not None:
                    used[path.removesuffix("/cpu.stat")] = usage
        return used

    def update(self, sample, draw):
        now, on_ac = self.clock(), sample["on_ac"]
        if on_ac != self.on_ac:  # Counting begins anew at the plug.
            self.on_ac, self.found, self.seconds = on_ac, {}, 0.0
        passed = now - self._at if self._at is not None else None
        # Without a sensor for the processor the battery tells, a little less exactly.
        watts = sample["power"] if sample["power"] is not None else draw
        if watts is not None:
            self._watts += watts
            self._watts_time += 1
        if passed is not None and passed < SECONDS:
            return
        used, whole = self._measure(), self._all_used()
        average = self._watts / self._watts_time if self._watts_time else None
        before, all_before = self._used, self._all
        self._used, self._all, self._at = used, whole, now
        self._watts = self._watts_time = 0.0
        self.now = {"package": average if sample["power"] is not None else None,
                    "rest": None, "draw": draw}
        if passed is None or passed > GAP or whole is None or all_before is None:
            return
        load = sample["load"] or 0
        above = None
        if average is not None:
            if self._rest is None or load < self._rest[0]:
                self._rest = load, average * (1 - min(0.9, load / 100))
            elif average < self._rest[1]:
                self._rest = self._rest[0], average
            rest = min(self._rest[1], average)
            above, self.now["rest"] = average - rest, rest
        busy, parts = max(1, whole - all_before), {}
        for path, usage in used.items():
            spent = usage - before.get(path, usage)
            if spent > 0:
                name = program_of(path.rsplit("/", 1)[1])
                kind = "system" if "/system.slice/" in path else "user"
                parts[name, kind] = parts.get((name, kind), 0) + spent
        busy = max(busy, sum(parts.values()))
        parts["", "kernel"] = busy - sum(parts.values())
        for item in self.found.values():
            item["watts"], item["percent"] = 0.0 if above is not None else None, 0.0
        self.seconds += passed
        for key, spent in parts.items():
            item = self.found.setdefault(key, {
                "name": key[0], "kind": key[1], "wh": 0.0, "busy": 0.0,
                "watts": None, "percent": 0.0})
            share = spent / busy
            item["percent"] = share * load
            item["busy"] += spent / 1e6
            if above is not None:
                item["watts"] = share * above
                item["wh"] += item["watts"] * passed / 3600

    def top(self):
        """The program that uses the most now, for a warning."""
        users = [i for i in self.found.values() if i["kind"] == "user" and i["watts"]]
        return max(users, key=lambda i: i["watts"], default={"name": ""})["name"]

    def read(self, count=12):
        found = sorted(self.found.values(), reverse=True,
                       key=lambda i: (i["wh"], i["busy"]))
        return {"on_ac": self.on_ac, "seconds": self.seconds, **self.now,
                "programs": found[:count]}
