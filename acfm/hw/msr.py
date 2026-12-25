"""Model-specific registers of the processor, through /dev/cpu/*/msr."""
import os


class Msr:
    def __init__(self, fs):
        self.fs = fs

    def _open(self, cpu, flags):
        return os.open(self.fs.path(f"/dev/cpu/{cpu}/msr"), flags)

    def read(self, cpu, register):
        """The 64-bit value, or None if it cannot be read."""
        try:
            handle = self._open(cpu, os.O_RDONLY)
        except OSError:
            return None
        try:
            data = os.pread(handle, 8, register)
        except OSError:
            return None
        finally:
            os.close(handle)
        return int.from_bytes(data, "little") if len(data) == 8 else None

    def write(self, cpu, register, value):
        """Raises OSError, for example when Secure Boot forbids it."""
        handle = self._open(cpu, os.O_WRONLY)
        try:
            os.pwrite(handle, value.to_bytes(8, "little"), register)
        finally:
            os.close(handle)
