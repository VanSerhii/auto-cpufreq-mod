"""Reads the names and places of data in the ACPI tables of the firmware.

A table is a program in bytecode (AML). Only two of its statements matter here:
OperationRegion, a piece of memory such as that of the laptop's controller, and
Field, which gives the bits of a region their names. They are found by their
opcodes; whatever does not fit the format to the last byte is no statement.
"""
from collections import namedtuple

Field = namedtuple("Field", "name space place bits")  # place: byte in the region
MEMORY, CONTROLLER = 0, 3  # Kinds of regions
HEADER = 36
FIRST = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZ_")
LATER = FIRST | frozenset(b"0123456789")
SIZES = {0x0A: 1, 0x0B: 2, 0x0C: 4, 0x0E: 8}


class NotAml(Exception):
    pass


def _length(code, at):
    """(number, position after it): the package length of the format."""
    lead = code[at]
    more = lead >> 6
    if not more:
        return lead & 0x3F, at + 1
    if lead & 0x30:
        raise NotAml
    value = lead & 0x0F
    for index in range(more):
        value |= code[at + 1 + index] << (4 + 8 * index)
    return value, at + 1 + more


def _segment(code, at):
    part = code[at:at + 4]
    if len(part) != 4 or part[0] not in FIRST or not LATER.issuperset(part):
        raise NotAml
    return part.decode("ascii")


def _name(code, at):
    """(last part of a name such as \\_SB.PCI0.ERAM, position after it)"""
    while code[at] in b"\\^":
        at += 1
    count = 1
    if code[at] == 0x2E:
        count, at = 2, at + 1
    elif code[at] == 0x2F:
        count, at = code[at + 1], at + 2
    if not count:
        raise NotAml
    for _part in range(count):
        last, at = _segment(code, at), at + 4
    return last, at


def _number(code, at):
    """The constant at this place, or None if it is calculated."""
    if code[at] in (0, 1):
        return code[at]
    size = SIZES.get(code[at])
    return int.from_bytes(code[at + 1:at + 1 + size], "little") if size else None


def _starts(code, opcode):
    at = code.find(opcode, HEADER)
    while at >= 0:
        yield at + len(opcode)
        at = code.find(opcode, at + 1)


def _regions(code):
    """{name: (kind, start or None)}"""
    found = {}
    for at in _starts(code, b"\x5b\x80"):
        try:
            name, at = _name(code, at)
            found.setdefault(name, (code[at], _number(code, at + 1)))
        except (NotAml, IndexError):
            continue
    return found


def _units(code, at, end):
    """(name, first bit, bits) of each entry between these positions."""
    bit = 0
    while at < end:
        if code[at] == 0x00:
            skipped, at = _length(code, at + 1)
            bit += skipped
        elif code[at] == 0x01:
            at += 3
        elif code[at] == 0x03:
            at += 4
        else:
            name = _segment(code, at)
            bits, at = _length(code, at + 4)
            yield name, bit, bits
            bit += bits
    if at != end:
        raise NotAml


def fields(code):
    """The named whole bytes of memory and of the controller."""
    regions, found = _regions(code), []
    for at in _starts(code, b"\x5b\x81"):
        try:
            length, inside = _length(code, at)
            end = at + length
            region, inside = _name(code, inside)
            if end > len(code) or region not in regions:
                continue
            units = list(_units(code, inside + 1, end))
        except (NotAml, IndexError):
            continue
        kind, start = regions[region]
        if kind in (MEMORY, CONTROLLER):
            found += [Field(name, kind, (start or 0) + bit // 8, bits)
                      for name, bit, bits in units if not bit % 8]
    return found


def constants(code, *numbers):
    """Those of these numbers that the table calculates with."""
    return {n for n in numbers if b"\x0c" + n.to_bytes(4, "little") in code}
