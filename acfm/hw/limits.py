"""Why the processor runs slower than it is asked to. Intel tells it in a
register; it is only read here, because writing to it can freeze some models.
"""
REGISTERS = (0x64F, 0x690)  # Skylake and newer; Haswell and Broadwell.
BITS = {
    0x64F: {"heat": (0, 1, 5), "pl1": (10,), "pl2": (11,), "supply": (6, 7, 8),
            "cores": (12, 13)},
    0x690: {"heat": (0, 1), "pl1": (9, 10), "pl2": (11,), "supply": (6, 8),
            "cores": (12, 13)},
}


class LimitReasons:
    def __init__(self, msr, cpu):
        self.msr, self.register = msr, None
        self.cpu = cpu.online[0] if cpu.online else 0
        if cpu.vendor == "Intel" and cpu.family == "6":
            self.register = next(
                (r for r in REGISTERS if msr.read(self.cpu, r) is not None), None)

    @property
    def names(self):
        return list(BITS[self.register]) if self.register else []

    def read(self):
        value = self.msr.read(self.cpu, self.register) if self.register else None
        if value is None:
            return []
        return [name for name, bits in BITS[self.register].items()
                if any(value >> bit & 1 for bit in bits)]
