"""Remembers over a crash which driver was being started.

A driver that freezes the computer leaves no time to clean up. So its name goes
to the disk before it is loaded, and is taken back once the computer has run with
it for a while. If the name is still there after a restart of the computer, that
driver was the last thing that happened: it is left out from then on.

A driver that has proved itself is not watched again, or pulling the plug at the
wrong moment would cost it. A new kernel has to prove it anew.
"""
import json
import logging
import os

log = logging.getLogger("auto-cpufreq-mod")

GOOD_AFTER = 180  # Seconds


class DriverWatch:
    def __init__(self, fs, path, clock):
        self.path, self.clock, self._since = path, clock, None
        self.boot = fs.read("/proc/sys/kernel/random/boot_id", "")
        self.kernel = fs.read("/proc/sys/kernel/osrelease", "")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.trying, self.proven = list(data["trying"]), dict(data["proven"])
            before = data["boot"]
        except (OSError, ValueError, KeyError, TypeError):
            self.trying, self.proven, before = [], {}, self.boot
        self.guilty = self.trying if before != self.boot else []
        if self.trying:
            self.end()

    def _save(self):
        """On the disk before it returns: the next moment may be the last one."""
        new = self.path.with_suffix(".new")
        try:
            with open(new, "w", encoding="utf-8") as file:
                json.dump({"boot": self.boot, "trying": self.trying,
                           "proven": self.proven}, file)
                file.flush()
                os.fsync(file.fileno())
            os.replace(new, self.path)
            folder = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(folder)
            finally:
                os.close(folder)
        except OSError as error:
            log.warning("%s: %s", self.path, error)
            return False
        return True

    def begin(self, names):
        """False if it cannot be written down: then better do not try."""
        self.trying = [n for n in names if self.proven.get(n) != self.kernel]
        self._since = self.clock()
        return not self.trying or self._save()

    def tick(self):
        if self.trying and self._since is not None and (
                self.clock() - self._since >= GOOD_AFTER):
            self.proven.update(dict.fromkeys(self.trying, self.kernel))
            self.end()

    def end(self):
        if self.trying:
            self.trying = []
            self._save()
