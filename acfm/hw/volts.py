"""Lower core voltage on Intel, through the overclocking mailbox (0x150).

The register has no official description. What is known comes from ThrottleStop
users and from the Plundervolt research, so this is kept narrow: only processors
where the layout is well known, only the cores with their cache, and only
downwards. A sleep or a restart of the computer brings the stock voltage back.
"""
MAILBOX = 0x150
BUSY = 1 << 63
READ, WRITE = 0x10, 0x11
PLANES = (0, 2)  # Cores and their cache share one supply and must move together.
UNIT = 1.024     # Units per mV: the offset is counted in 1/1024 V.
DEEPEST = 125    # mV below stock.
# Haswell to Comet Lake.
MODELS = {0x3C, 0x45, 0x46, 0x3D, 0x47, 0x4E, 0x5E, 0x8E, 0x9E, 0xA5, 0xA6}


def encode(units):
    """An 11-bit signed number in the upper bits."""
    return (units & 0x7FF) << 21


def decode(data):
    units = data >> 21 & 0x7FF
    return units - 0x800 if units & 0x400 else units


class Volts:
    def __init__(self, msr, cpus):
        self.msr, self.cpus = msr, cpus  # One CPU for each package.

    def _ask(self, cpu, command, plane, data=0):
        """The answer of the mailbox, or None when it refuses."""
        try:
            self.msr.write(cpu, MAILBOX, BUSY | plane << 40 | command << 32 | data)
        except OSError:
            return None
        for _try in range(10):
            answer = self.msr.read(cpu, MAILBOX)
            if answer is None:
                return None
            if not answer & BUSY:
                return None if answer >> 32 & 0xFF else answer & 0xFFFFFFFF
        return None

    def read(self):
        """{"cpu:plane": units}, or None when any of them cannot be read."""
        found = {}
        for cpu in self.cpus:
            for plane in PLANES:
                data = self._ask(cpu, READ, plane)
                if data is None:
                    return None
                found[f"{cpu}:{plane}"] = decode(data)
        return found

    def write(self, offsets):
        """True when all of them are really in force afterwards."""
        for name, units in offsets.items():
            cpu, plane = map(int, name.split(":"))
            if self._ask(cpu, WRITE, plane, encode(units)) is None:
                return False
        return self.read() == offsets

    def works(self, stock):
        """Try one unit, about 1 mV: many BIOS versions ignore changes."""
        good = self.write({name: units - 1 for name, units in stock.items()})
        return self.write(stock) and good


def lowered(stock, millivolts):
    """Never above stock, whatever is asked for."""
    units = round(max(0, min(DEEPEST, millivolts)) * UNIT)
    return {name: value - units for name, value in stock.items()}
