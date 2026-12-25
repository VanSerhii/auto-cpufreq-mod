"""The only place that touches /sys and /proc.

Every path goes through one root folder, so tests can run the real code on a
made-up machine.
"""
from pathlib import Path


class Sysfs:
    def __init__(self, root="/"):
        self.root = Path(root)

    def path(self, path):
        return self.root / str(path).lstrip("/")

    def exists(self, path):
        return self.path(path).exists()

    def read(self, path, default=None):
        """Text of a file without outer spaces, or default if unreadable."""
        try:
            return self.path(path).read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return default

    def read_bytes(self, path):
        try:
            return self.path(path).read_bytes()
        except OSError:
            return b""

    def read_at(self, path, start, count):
        """These bytes and no others: each one is a question to the hardware."""
        try:
            with open(self.path(path), "rb", buffering=0) as file:
                file.seek(start)
                return file.read(count) or b""
        except OSError:
            return b""

    def read_int(self, path, default=None):
        try:
            return int(self.read(path, ""))
        except ValueError:
            return default

    def write(self, path, value):
        """Write a value. Raises OSError when the kernel refuses it."""
        with open(self.path(path), "w", encoding="ascii") as stream:
            stream.write(str(value))

    def glob(self, pattern):
        """Matching paths, as seen from the root, in natural order."""
        found = self.root.glob(pattern.lstrip("/"))
        return sorted(
            ("/" + str(p.relative_to(self.root)) for p in found), key=natural_key
        )


def natural_key(text):
    key, digits = [], ""
    for char in str(text):
        if char.isdigit():
            digits += char
            continue
        if digits:
            key.append((0, int(digits), ""))
            digits = ""
        key.append((1, 0, char))
    if digits:
        key.append((0, int(digits), ""))
    return key


def parse_cpu_list(text):
    """'0-3,8' -> [0, 1, 2, 3, 8]. Also accepts the space-separated form."""
    cpus = []
    for part in (text or "").replace(",", " ").split():
        first, _, last = part.partition("-")
        try:
            cpus.extend(range(int(first), int(last or first) + 1))
        except ValueError:
            continue
    return cpus
