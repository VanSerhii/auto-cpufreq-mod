"""The busiest programs, read from /proc without any special rights."""
import os
import signal

from ..hw.sysfs import Sysfs


# Ending one of these logs the user out or closes this very window.
VITAL = ("gnome-shell", "systemd", "dbus-", "gnome-session", "gdm", "Xwayland", "pipewire",
         "wireplumber", "kwin", "plasmashell", "Xorg")


class ProcessList:
    def __init__(self, fs=None):
        self.fs = fs or Sysfs()
        self.page = os.sysconf("SC_PAGE_SIZE")
        self._before = {}
        self._total = 0

    def _stat(self, pid):
        """(name, used ticks, start time, memory in bytes), or None."""
        text = self.fs.read(f"/proc/{pid}/stat")
        if not text:
            return None
        # The name is in brackets and may itself contain brackets and spaces.
        end = text.rfind(")")
        fields = text[end + 2:].split()
        try:
            return (text[text.index("(") + 1:end], int(fields[11]) + int(fields[12]),
                    int(fields[19]), int(fields[21]) * self.page)
        except (IndexError, ValueError):
            return None

    def _full_name(self, path, name):
        """The kernel cuts names after 15 letters; the command line has the rest."""
        if len(name) < 15:
            return name
        for part in (self.fs.read(f"{path}/cmdline", "") or "").split("\0")[:2]:
            whole = part.rsplit("/", 1)[-1]
            if whole.startswith(name):
                return whole
        return name

    def busiest(self, count=5):
        """Percent of the whole processor since the last call. The first call
        has nothing to compare with and returns an empty list."""
        line = (self.fs.read("/proc/stat", "") or "").partition("\n")[0]
        total = sum(int(x) for x in line.split()[1:9])
        passed, self._total, first = total - self._total, total, not self._before
        now, found = {}, []
        for path in self.fs.glob("/proc/[0-9]*"):
            pid = int(path.rsplit("/", 1)[1])
            stat = self._stat(pid)
            if stat is None:
                continue
            name, used, started, memory = stat
            if memory == 0:
                continue  # A part of the kernel, not a program.
            now[pid, started] = used
            before = self._before.get((pid, started))
            if before is not None and passed > 0 and used > before:
                found.append({
                    "pid": pid, "started": started, "name": name, "memory": memory,
                    "percent": 100 * (used - before) / passed,
                    "own": self._owner(path) == os.getuid(),
                    "vital": pid == os.getpid() or name.startswith(VITAL),
                })
        self._before = now
        found.sort(key=lambda p: p["percent"], reverse=True)
        found = [] if first else found[:count]
        for item in found:
            item["name"] = self._full_name(f"/proc/{item['pid']}", item["name"])
        return found

    def _owner(self, path):
        try:
            return self.fs.path(path).stat().st_uid
        except OSError:
            return None

    def end(self, pid, started):
        """Ask a program to close. False if it is no longer the same program."""
        stat = self._stat(pid)
        if stat is None or stat[2] != started:
            return False
        os.kill(pid, signal.SIGTERM)
        return True
