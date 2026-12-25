"""The fan of laptops that tell its speed to their own firmware only.

The controller of the laptop (EC) counts the turns, but the makers rarely tell
Linux where. There are three ways to find out, from the surest on:

1. Boards whose tables somebody has read, by the name of the board.
2. The tables of this very laptop. Its firmware has a name for the place and
   often calculates with it; only names whose meaning is proved by the tables
   of many laptops count (see `places`).
3. The list of NBFC-Linux, by the exact model. It knows only how far the fan is
   from its full speed, so this gives a percentage.

What comes from 2 and 3 is shown only once the fan has really been seen
turning. Never guess here: another laptop has something else at the same place.

Only reading, through the ec_sys module of the kernel. Writing to a controller
can stop the fan, and that module refuses it unless it is asked for.
"""
import re
from collections import namedtuple

from . import aml
from .laptops import FANS

IO = "/sys/kernel/debug/ec/ec0/io"
MODULE = "ec_sys"
TABLES = "/sys/firmware/acpi/tables"
FASTEST = 9900
MOST_PERCENT = 110  # The full speeds of the list are rounded.

# speeds: ((first byte, count of bytes, its meaning), ...), one for each fan
Way = namedtuple("Way", "source speeds percent", defaults=(False,))


def word(raw):
    return int.from_bytes(raw, "little")


def hundreds(raw):
    return raw[0] * 100


def each_turn(ticks):
    """The controller measures the time of a turn: `ticks` in a minute."""
    return lambda raw: ticks // word(raw) if any(raw) else 0


def share(low, high):
    """Percent of the full speed. In some controllers full speed is the lower number."""
    return lambda raw: max(0, round(100 * (word(raw) - low) / (high - low)))


HUNDREDS = Way("board", ((0x11, 1, hundreds),))
TURN_TIME = Way("board", ((0xB2, 2, each_turn(480_000)),))
HP = {
    "85F3": HUNDREDS,  # Laptop 15-dw2xxx
    "84A7": HUNDREDS,  # Laptop 15-da0xxx
    "84AE": HUNDREDS,  # Laptop 15-db0xxx
    "8A1B": HUNDREDS,  # 255 G9
    "876F": HUNDREDS,  # ENVY x360 15-ee0xxx
    "8824": HUNDREDS,  # ENVY x360 13-bd0xxx
    "8929": HUNDREDS,  # ENVY x360 13-ay1xxx
    "8A29": HUNDREDS,  # ENVY x360 15-ew0xxx
    "891F": HUNDREDS,  # Spectre x360 16-f2xxx
    "8744": HUNDREDS,  # Pavilion Gaming 17-cd1xxx
    "87FE": TURN_TIME,  # Laptop 15-dy2xxx
}
# Numbers that the firmware divides by a time of a turn to get the speed.
PAIR, BUSINESS, TOSHIBA, ASUS = 480_000, 0x3C000, 0xF0000, 0x41CDB4
SHORT = {"hewlett-packard": "hp", "asustek": "asus", "micro-star": "msi"}


def is_hp(maker):
    return maker.startswith(("hp", "hewlett-packard"))


def places(tables, maker):
    """Where the tables of a laptop say that its fans are: a Way, or None.

    Checked with the tables of 375 models from github.com/linuxhw/ACPI."""
    found, used, names = {}, set(), set()
    for code in tables:
        used |= aml.constants(code, PAIR, BUSINESS, TOSHIBA, ASUS)
        if b"RTAH" in code:
            names.add("RTAH")
        for field in aml.fields(code):
            found.setdefault((field.name, field.bits), []).append(field)

    def at(name, bits, *wanted, kinds=(aml.CONTROLLER,)):
        """The byte of this field. The controller's memory may be mapped, too."""
        for field in found.get((name, bits), ()):
            place = field.place if field.space == aml.CONTROLLER else field.place & 0xFF
            if field.space in kinds and place + bits // 8 <= 256 and (
                    not wanted or place in wanted):
                return place
        return None

    def several(meaning, count, *spots):
        return Way("tables", tuple((spot, count, meaning) for spot in spots
                                   if spot is not None))

    both = (aml.CONTROLLER, aml.MEMORY)
    if PAIR in used:  # Quanta, mostly in HP: two halves of a time
        halves = [(at(f"RPM{n}", 8), at(f"RPM{n + 1}", 8)) for n in (1, 3)]
        spots = [low for low, high in halves if low is not None and high == low + 1]
        if spots and spots[0] == halves[0][0]:
            return several(each_turn(PAIR), 2, *spots)
    if is_hp(maker):
        if (spot := at("FRPM", 8, 0x11, kinds=both)) is not None:
            return several(hundreds, 1, spot)
        if BUSINESS in used and (spot := at("FRDC", 8)) is not None:
            return several(each_turn(BUSINESS), 1, spot)
    if TOSHIBA in used and at("FSPD", 16) is not None and at("FSP2", 16) is not None:
        return several(each_turn(TOSHIBA), 2, at("FSPD", 16), at("FSP2", 16))
    # With RTAH it has first to choose a page of the controller: that is writing.
    if ASUS in used and "RTAH" not in names and at("TAH0", 16) is not None:
        return several(each_turn(ASUS // 2), 2, at("TAH0", 16), at("TAH1", 16))
    if maker.startswith("lenovo"):
        first = at("FANS", 8, 6, kinds=both), at("ERPM", 8, 6, kinds=both)
        if first != (None, None):
            return several(hundreds, 1, 6, at("FA2S", 8, 7, kinds=both))
    if maker.startswith("gigabyte") and at("RPM1", 16, 0xFC) and at("RPM2", 16, 0xFE):
        return several(lambda raw: int.from_bytes(raw, "big"), 2, 0xFC, 0xFE)
    if maker.startswith("sony") and at("FRPM", 16) is not None:
        return several(word, 2, at("FRPM", 16))
    return None


def hints(tables):
    """Names in the controller that sound like a fan: for reports about laptops
    that are not known yet."""
    found = {f"{f.name} 0x{f.place:02X}/{f.bits}" for code in tables
             for f in aml.fields(code) if f.space == aml.CONTROLLER
             and re.search(r"FAN|RPM|TAC|TAH|FSP|FRD|FNS", f.name)}
    return ", ".join(sorted(found)[:24])


def listed(read):
    """The entry of the NBFC list for exactly this model."""
    get = lambda name: " ".join((read(f"/sys/class/dmi/id/{name}", "") or "").lower().split())
    maker = get("sys_vendor").split(" ")[0]
    for model in (get("product_name"), get("product_version")):
        for name in (model, f"{maker} {model}", f"{SHORT.get(maker, maker)} {model}"):
            if model and name in FANS:
                return Way("list", tuple((place, size, share(low, high))
                                         for place, size, low, high in FANS[name]), True)
    return None


class EcFan:
    """known: it is sure that this is the fan. read(): the speed of each fan."""

    def __init__(self, fs, load=lambda _name: None, laptop=False):
        self.fs = fs
        self.known, self.ways, self._hints = False, [], ""
        maker = (fs.read("/sys/class/dmi/id/board_vendor", "") or "").lower()
        board = (fs.read("/sys/class/dmi/id/board_name", "") or "").upper()
        sure = HP.get(board) if is_hp(maker) else None
        if sure:
            self.ways = [sure]
        elif laptop:
            tables = self._tables()
            self.ways = [way for way in (places(tables, maker), listed(fs.read)) if way]
            self._hints = hints(tables)
        if self.ways and not fs.exists(IO):
            load(MODULE)
        if sure:
            self.known = bool(self._ask(sure))

    def _tables(self):
        names = [f"{TABLES}/DSDT", *self.fs.glob(f"{TABLES}/SSDT*")]
        return [code for code in map(self.fs.read_bytes, names) if code]

    @property
    def percent(self):
        return self.known and self.ways[0].percent

    @property
    def source(self):
        """For the problem report."""
        if not self.ways:
            return f"place unknown; names: {self._hints or 'none'}"
        said = ", ".join(f"{way.source} at " + "+".join(f"0x{s[0]:02X}" for s in way.speeds)
                         for way in self.ways)
        return said + ("" if self.known else f", not seen turning; names: {self._hints}")

    def _ask(self, way):
        speeds = []
        for start, count, meaning in way.speeds:
            raw = self.fs.read_at(IO, start, count)
            if len(raw) != count:
                continue
            speed = meaning(raw)
            if raw == b"\xff" * count and (not way.percent or speed >= 100):
                continue  # The controller does not answer.
            if way.percent and speed <= MOST_PERCENT:
                speeds.append(min(100, speed))
            elif not way.percent and speed <= FASTEST:
                speeds.append(speed)
        return speeds

    def try_out(self):
        """Is it there that a fan turns? The first way that says so is kept."""
        for way in self.ways:
            if not self.known and any(self._ask(way)):
                self.known, self.ways = True, [way]

    def read(self):
        return self._ask(self.ways[0]) if self.known else []
