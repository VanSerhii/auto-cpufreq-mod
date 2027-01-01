"""Finding the sensors of a desktop board: its fans, voltages and temperatures.

A small chip on the board measures them. The kernel has drivers for most of
these chips but loads none by itself, because the chip does not announce
itself. Each driver looks for its own chip and leaves when it is not there, so
trying them one after the other is enough. This is done only when the user asks
for it, and never with parameters such as ignore_resource_conflict: if the
firmware uses the chip too, both at once could crash the computer.

Dell computers are different: their firmware counts the turns itself, and a
driver of the kernel asks it. By itself Linux loads that driver only on the
models of its list, which has the OptiPlex 7050 but not the 3050. With its
parameter ignore_dmi it tries the others, too. It still leaves unless a firmware
of Dell answers, and still spares the models that freeze. Never use "force",
which drops both of these checks.
"""
import logging
import subprocess

from . import ec_fan
from .battery import is_laptop

log = logging.getLogger("auto-cpufreq-mod")

# The chips of desktop boards: Nuvoton, ITE, Fintek, Winbond, SMSC, National.
DRIVERS = ("nct6775", "it87", "f71882fg", "w83627ehf", "nct6683", "sch5627", "sch5636",
           "dme1737", "f71805f", "smsc47b397", "smsc47m1", "pc87427")
LIKELY = {"gigabyte": "it87", "fujitsu": "sch5627"}  # Tried first there.
DELL = "dell_smm_hwmon"
DELL_UNIT = "auto-cpufreq-mod-dell.service"  # Has the parameter in it.
HP = "hp_wmi_sensors"  # Asks the firmware of HP computers for offices.
DISKS = "drivetemp"    # Disks with a SATA cable
KNOWN = (*DRIVERS, DELL, HP, DISKS)
CRASHED = 1 << 7       # In "tainted": the kernel has had an internal error.
EMPTY = ("to be filled", "system product", "system manufacturer", "default string",
         "not applicable", "o.e.m.", "none")
SECONDS = 15


def _systemd(action, unit):
    """systemd does it: the service itself may not touch kernel modules."""
    try:
        subprocess.run(["systemctl", action, unit], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=SECONDS, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        log.warning("%s: %s", unit, error)
        return False
    return True


def load(name):
    """False if it hangs. A driver without its chip just leaves: that is fine."""
    if name not in (*KNOWN, ec_fan.MODULE):
        raise ValueError(name)
    return _systemd("restart", DELL_UNIT if name == DELL else f"modprobe@{name}.service")


def unload(name):
    if name not in KNOWN:
        raise ValueError(name)
    return _systemd("restart", f"auto-cpufreq-mod-unload@{name}.service")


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
    def __init__(self, fs, load=load, unload=None):
        self.fs, self._load = fs, load
        self._unload = unload or (globals()["unload"] if load is globals()["load"]
                                  else lambda _name: None)

    def _chips(self, kind="fan"):
        """{(path, name)} of the chips that measure something of this kind."""
        wanted = ("temp",) if kind == "disk" else ("fan", "in")
        return {(chip, self.fs.read(f"{chip}/name", "?"))
                for chip in self.fs.glob("/sys/class/hwmon/hwmon*")
                if any(self.fs.glob(f"{chip}/{what}[0-9]*_input") for what in wanted)}

    def _maker(self, file="sys_vendor"):
        return (self.fs.read(f"/sys/class/dmi/id/{file}", "") or "").lower()

    def plan(self, portable, has_fan, left_out=()):
        """[(kind, driver)] worth a try here. One of each kind is enough, so that
        nothing is tried without need."""
        if " hypervisor" in (self.fs.read("/proc/cpuinfo", "") or ""):
            return []  # A virtual machine has no board.
        names = []
        if not has_fan:
            if self._maker().startswith(("dell", "alienware")):
                names.append(DELL)
            if self._maker().startswith(("hp", "hewlett")):
                names.append(HP)
            if not portable:  # Laptops have no such chip.
                board = self._maker("board_vendor")
                names += [d for start, d in LIKELY.items() if board.startswith(start)]
                names += DRIVERS
        found = [("fan", name) for name in dict.fromkeys(names)]
        if any(self.fs.read(vendor) == "ATA"
               for vendor in self.fs.glob("/sys/block/sd*/device/vendor")) and not any(
                   name == "drivetemp" for _path, name in self._chips("disk")):
            found.append(("disk", DISKS))
        return [(kind, name) for kind, name in found if name not in left_out]

    def _crashed(self):
        return bool((self.fs.read_int("/proc/sys/kernel/tainted") or 0) & CRASHED)

    def attempt(self, kind, name):
        """True if the driver has found something, None if it does harm."""
        before, crashed = self._chips(kind), self._crashed()
        answered = self._load(name) is not False
        if not answered or self._crashed() and not crashed:
            log.warning("%s does harm here and is left out", name)
            return None
        found = bool(self._chips(kind) - before)
        log.info("%s: %s", name, "found" if found else "nothing")
        return found

    def forget(self, names):
        for name in names:
            self._unload(name)

    def laptop_fan(self):
        return ec_fan.EcFan(self.fs, self._load, is_laptop(self.fs))

    def restore(self, names):
        for name in names:
            # Ubuntu may have learnt the model: then its driver stays as it is.
            if name != DELL or "dell_smm" not in {n for _p, n in self._chips()}:
                self._load(name)
