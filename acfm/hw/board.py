"""Finding the sensors of a desktop board: its fans, voltages and temperatures.

A small chip on the board measures them. The kernel has drivers for most of
these chips but loads none by itself, because the chip does not announce
itself. Each driver looks for its own chip and leaves when it is not there, so
trying them one after the other is enough. This is done only when the user asks
for it, and never with parameters such as ignore_resource_conflict: if the
firmware uses the chip too, both at once could crash the computer.
"""
import logging
import subprocess

from . import ec_fan
from .battery import is_laptop

log = logging.getLogger("auto-cpufreq-mod")

# The makers of the chips: Nuvoton, ITE, Fintek, Winbond, SMSC.
DRIVERS = ("nct6775", "it87", "f71882fg", "w83627ehf", "nct6683", "sch5627", "sch5636",
           "dme1737")
LIKELY = {"gigabyte": "it87", "fujitsu": "sch5627"}  # Tried first there.
EMPTY = ("to be filled", "system product", "system manufacturer", "default string",
         "not applicable", "o.e.m.", "none")
SECONDS = 15


def load(name):
    """systemd does it: the service itself may not touch kernel modules."""
    if name not in (*DRIVERS, ec_fan.MODULE):
        raise ValueError(name)
    try:
        subprocess.run(["systemctl", "restart", f"modprobe@{name}.service"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=SECONDS, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        log.warning("%s was not loaded: %s", name, error)


def real(text):
    """A name that the maker has really filled in."""
    return "" if text.lower().strip().startswith(EMPTY) or "o.e.m." in text.lower() else text


def computer(read):
    """'HP Laptop 15', or the name of the board where the computer has none."""
    get = lambda name: real(read(f"/sys/class/dmi/id/{name}") or "")
    maker, model = get("sys_vendor"), get("product_name")
    if not model:
        maker, model = get("board_vendor") or maker, get("board_name")
    return model if model.lower().startswith(maker.lower()) else f"{maker} {model}".strip()


class Board:
    def __init__(self, fs, load=load):
        self.fs, self._load = fs, load

    def _chips(self):
        return {self.fs.read(f"{chip}/name", "?")
                for chip in self.fs.glob("/sys/class/hwmon/hwmon*")
                if self.fs.glob(f"{chip}/fan*_input") or self.fs.glob(f"{chip}/in*_input")}

    def can_search(self, portable, has_fan):
        """Laptops have no such chip, and a virtual machine has no board."""
        flags = self.fs.read("/proc/cpuinfo", "") or ""
        return not portable and not has_fan and " hypervisor" not in flags

    def search(self):
        """The name of the driver that has found something, or ''."""
        maker = (self.fs.read("/sys/class/dmi/id/board_vendor", "") or "").lower()
        first = [d for start, d in LIKELY.items() if maker.startswith(start)]
        before = self._chips()
        for name in dict.fromkeys((*first, *DRIVERS)):
            self._load(name)
            if self._chips() - before:
                log.info("Sensors of the board found: %s", name)
                return name
        log.info("No sensors of the board found")
        return ""

    def laptop_fan(self):
        return ec_fan.EcFan(self.fs, self._load, is_laptop(self.fs))

    def restore(self, names):
        for name in names:
            self._load(name)
