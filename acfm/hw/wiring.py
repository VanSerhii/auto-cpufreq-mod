"""What the numbered inputs of a sensor chip are connected to on a real board.

The chip only counts: input 1, input 2. Which input measures what, and through
which divider, was decided by the maker of the board, and nothing in the
computer tells it. So programs such as HWiNFO and AIDA64 carry a table of
boards, and so do we: boards.py, made from LibreHardwareMonitor. The voltages
are named only if the rails of the power supply come out right. A wrong name
would be worse than none.
"""
import re

from .board import real
from .boards import BOARDS, LAYOUTS

# The parts of the table and the chips they are for, as Linux names them.
KINDS = {
    "ite-old": ("it87", "it8712", "it8716", "it8718", "it8720"),
    "ite": ("it8613", "it8620", "it8628", "it8686", "it8689", "it8721", "it8728",
            "it8771", "it8772"),
    "ite-second": ("it8790", "it8792", "it87952"),
    "nct-old": ("nct6775", "nct6776"),
    "nct": ("nct6779", "nct6791", "nct6792", "nct6793", "nct6795", "nct6796", "nct6797",
            "nct6798", "nct6799")}
# Newer drivers double these, older ones do not.
UNSURE = {"nct6798": ("in9", "in10", "in11"), "nct6799": ("in9", "in10", "in11")}
MAKERS = {"micro-star": "msi", "asustek": "asus", "elitegroup": "ecs"}
# Boards of one series are wired alike: lm-sensors (GA-B75-D3V) and
# LibreHardwareMonitor (GA-B75M-D3H) agree, and a real H77M-D3H does too.
SEVEN_SERIES = {
    "in0": ("vtt", 1), "in1": ("3v3", 1.635), "in2": ("12v", 6.0), "in3": ("5v", 2.5),
    "in4": ("vaxg", 1), "in5": ("vcore", 1), "in6": ("dram", 1),
    "fan1": ("cpu_fan", 1), "fan2": ("case_fan:1", 1), "fan3": ("case_fan:2", 1),
    "fan4": ("case_fan:3", 1), "temp1": ("system", 1)}
SERIES = (("it8728", "gigabyte", r"(GA-)?(B75|H77|Z77|Q77|Q75|H75)", SEVEN_SERIES),)
RAILS = {"3v3": 3.3, "5v": 5.0, "12v": 12.0}
TOLERANCE = 0.08
# What these can be at all. Outside of it the input is not connected.
POSSIBLE = {
    "vtt": (0.8, 1.4), "vaxg": (0.2, 1.6), "vcore": (0.2, 1.8), "dram": (1.0, 2.2),
    "agent": (0.5, 1.6), "soc": (0.4, 1.6), "chipset": (0.6, 2.7), "vbat": (1.5, 3.6),
    "standby": (3.0, 3.6), "standby5": (4.5, 5.5), "chip_supply": (3.0, 3.6)}


def _known(name, maker, board):
    """The entry of this very board, or of its series, or {}."""
    for start, short in MAKERS.items():
        if maker.startswith(start):
            maker = short
    for (brand, kind), names in BOARDS.items():
        if name in KINDS[kind] and maker.startswith(brand) and board.lower() in names:
            return LAYOUTS[names[board.lower()]]
    for driver, start, boards, inputs in SERIES:
        if name == driver and maker.startswith(start) and re.match(boards, board):
            return inputs
    return {}


def layout(fs, chip):
    """{"in2": ("12v", 6.0), ...} for this chip on this board, or {}."""
    name = fs.read(f"{chip}/name", "") or ""
    maker = (fs.read("/sys/class/dmi/id/board_vendor", "") or "").lower()
    board = real(fs.read("/sys/class/dmi/id/board_name", "") or "").strip()
    inputs = _known(name, maker, board)
    if not inputs:
        return {}
    # An input that is measured inside the chip proves nothing about the board.
    rails = [(fs.read_int(f"{chip}/{stem}_input") or 0) / 1000 * factor / RAILS[meaning]
             for stem, (meaning, factor) in inputs.items()
             if meaning in RAILS and factor != 1]
    sure = rails and all(abs(share - 1) <= TOLERANCE for share in rails)
    if any(abs(share - 1) > TOLERANCE for share in rails):
        return {}  # Another revision of the board, so the fans may differ as well.
    return {stem: known for stem, known in inputs.items()
            if (sure or not stem.startswith("in")) and stem not in UNSURE.get(name, ())}


def explain(inputs, stem, value):
    """(meaning, real value). The meaning is "" where it is not known."""
    meaning, factor = inputs.get(stem, ("", 1))
    low, high = POSSIBLE.get(meaning, (None, None))
    if low is not None and not low <= value * factor <= high:
        return "", value
    return meaning, value * factor
