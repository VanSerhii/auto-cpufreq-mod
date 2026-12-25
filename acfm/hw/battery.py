"""Everything that Linux knows about a battery, and what follows from it.

The kernel does not tell how many cells there are, what shape they have or
whether the battery can be taken out. The voltage gives the first, the voltage
of one cell hints at the second, and ACPI or the BIOS sometimes tell the third.
Each answer comes with its source, so that the window never sells a guess as a
measurement.
"""
import math
import re

SUPPLY = "/sys/class/power_supply"
TABLES = "/sys/firmware/dmi/tables/DMI"
# Kinds of cases in the SMBIOS standard: portable, laptop, notebook, hand held,
# sub-notebook, tablet, convertible, detachable. Then desktops, towers, all in
# one, mini computers and servers.
LAPTOPS = {8, 9, 10, 11, 14, 30, 31, 32}
DESKTOPS = {3, 4, 5, 6, 7, 13, 15, 16, 17, 23, 24, 25, 28, 34, 35, 36}
SMOOTH = 90  # Seconds. The present power jumps too much for a forecast.
# Volts of one cell, by chemistry. Everything unknown in a computer is lithium.
CELL = {"nimh": 1.2, "nicd": 1.2, "life": 3.2, "lead": 2.0}
FULL_SPEED, LAST_SPEED = 0.80, 0.15  # Charging slows down from the first to the last.
CHEMISTRY = {3: "Lead", 4: "NiCd", 5: "NiMH", 6: "Li-ion", 7: "Zinc air", 8: "Li-poly"}


def is_portable(fs):
    """Has a battery of its own; that of a mouse does not count."""
    return any(fs.read(f"{path}/type") == "Battery" and fs.read(f"{path}/scope") != "Device"
               for path in fs.glob(f"{SUPPLY}/*"))


def is_laptop(fs):
    """By the kind of case that the maker has entered, or else by a battery."""
    case = fs.read_int("/sys/class/dmi/id/chassis_type", 0)
    if case in LAPTOPS or case in DESKTOPS:
        return case in LAPTOPS
    return is_portable(fs)


def speed(level):
    """How fast a lithium battery charges at this level (0 to 1), of its best."""
    if level <= FULL_SPEED:
        return 1.0
    part = min(1.0, (level - FULL_SPEED) / (1 - FULL_SPEED))
    return 1 - (1 - LAST_SPEED) * part


def seconds_to_charge(full, level, goal, watts):
    """From one level to another, if it takes this many watts at the first one."""
    if not watts or watts < 0.3 or not full or goal - level < 0.004:
        return None
    best, steps = watts / speed(level), 50
    part = (goal - level) / steps
    return 3600 * sum(full * part / (best * speed(level + part * (i + 0.5)))
                      for i in range(steps))


def dmi_batteries(data):
    """Portable batteries (type 22) in the tables of the BIOS."""
    found, at = [], 0
    while at + 4 <= len(data):
        kind, size = data[at], data[at + 1]
        if size < 4:
            break
        end = data.find(b"\0\0", at + size)
        if end < 0:
            break
        block = data[at:at + size]
        words = [w.decode("latin-1").strip() for w in data[at + size:end].split(b"\0")]
        text = lambda i: words[block[i] - 1] if len(block) > i and 0 < block[i] <= len(
            words) else ""
        if kind == 22 and size > 9:
            made = re.search(r"\b(\d{1,2})/(?:(\d{1,2})/)?(20\d\d)\b", text(6))
            date = f"{made[3]}-{int(made[1]):02}" if made and 0 < int(made[1]) < 13 else ""
            if not date and size > 0x13:
                packed = int.from_bytes(block[0x12:0x14], "little")
                year, month = 1980 + (packed >> 9), packed >> 5 & 15
                if 2005 <= year <= 2060 and 1 <= month <= 12:
                    date = f"{year}-{month:02}"
            found.append({"location": text(4), "maker": text(5), "made": date,
                          "chemistry": CHEMISTRY.get(block[9], "")})
        at = end + 2
        if kind == 127:
            break
    return found


def cells_of(nominal, volts, percent, chemistry):
    """(cells in series, volts of one by design or None). None, None if unknown."""
    kind = re.sub(r"[^a-z]", "", (chemistry or "").lower())
    one = next((v for k, v in CELL.items() if k in kind), None)
    if one:
        count = round((nominal or volts or 0) / one)
        return (count, one) if 1 <= count <= 16 else (None, None)
    if nominal:
        count = round(nominal / 3.72)
        if 1 <= count <= 8 and 3.55 <= nominal / count <= 3.95:
            return count, nominal / count
    if volts:  # Some makers write nonsense as the design voltage.
        count = round(volts / (3.45 + 0.0085 * (50 if percent is None else percent)))
        if 1 <= count <= 8 and 2.8 <= volts / count <= 4.5:
            return count, None
    return None, None


class Batteries:
    def __init__(self, fs, clock):
        self.fs, self.clock = fs, clock
        self._facts, self._power, self._tables = {}, {}, None

    def _number(self, path, *names, unit=1e6):
        for name in names:
            value = self.fs.read_int(f"{path}/{name}")
            if value is not None:
                return abs(value) / unit
        return None

    def _from_bios(self, path):
        if self._tables is None:
            self._tables = dmi_batteries(self.fs.read_bytes(TABLES))
        paths = [p for p in self.fs.glob(f"{SUPPLY}/*")
                 if self.fs.read(f"{p}/type") == "Battery"
                 and self.fs.read(f"{p}/scope") != "Device"]
        # Only if it is certain which one is meant.
        return self._tables[paths.index(path)] if len(paths) == len(self._tables) else {}

    def _identify(self, path, volts, percent, full_ah):
        """What does not change as long as this battery is in the computer."""
        read = lambda name: self.fs.read(f"{path}/{name}", "").strip("\0 ")
        bios = self._from_bios(path)
        chemistry = read("technology")
        if chemistry in ("", "Unknown"):
            chemistry = bios.get("chemistry", "")
        nominal = self._number(path, "voltage_min_design")
        count, one = cells_of(nominal, volts, percent, chemistry)
        kind = chemistry.lower()
        flat = "poly" in kind or kind == "lip" or (one is not None and one >= 3.75)
        round_cells = one is not None and not flat
        # A round cell holds 2 to 3.4 Ah. Two or three of them often work as one.
        beside = max(1, min(4, round(full_ah / 2.5))) if round_cells and full_ah else 1

        place = bios.get("location", "").lower()
        if any(self.fs.exists(f"{path}/device/{p}eject") for p in ("", "firmware_node/")):
            built_in, source = False, "acpi"
        elif re.search(r"internal|built|embedded|fixed", place):
            built_in, source = True, "bios"
        elif re.search(r"external|removable|slice|ultrabay|bay\b", place):
            built_in, source = False, "bios"
        elif flat or round_cells:
            built_in, source = flat, "cells"
        else:
            built_in, source = True, ""
        year = self.fs.read_int(f"{path}/manufacture_year")
        month = self.fs.read_int(f"{path}/manufacture_month")
        made = f"{year}-{month:02}" if year and month else bios.get("made", "")
        return {
            "maker": read("manufacturer") or bios.get("maker", ""),
            "serial": read("serial_number"), "made": made, "chemistry": chemistry,
            "volts_design": nominal, "cells": count, "beside": beside,
            "built_in": built_in, "built_in_source": source,
        }

    def _smooth(self, path, status, watts):
        now = self.clock()
        before = self._power.get(path)
        if watts is None:
            return None
        if before is None or before[0] != status or not 0 <= now - before[1] < 60:
            value = watts
        else:
            part = 1 - math.exp(-(now - before[1]) / SMOOTH)
            value = before[2] + part * (watts - before[2])
        self._power[path] = (status, now, value)
        return value

    def read(self, path):
        text = lambda name, default="": self.fs.read(f"{path}/{name}", default)
        volts, amps = self._number(path, "voltage_now"), self._number(path, "current_now")
        watts = self._number(path, "power_now")
        if watts is None and volts is not None and amps is not None:
            watts = volts * amps
        elif amps is None and watts is not None and volts:
            amps = watts / volts
        percent, status = self.fs.read_int(f"{path}/capacity"), text("status", "Unknown")

        # Some batteries count in Wh, others in Ah. The window shows both.
        nominal = self._number(path, "voltage_min_design") or volts
        size = {}
        for key in ("now", "full", "full_design"):
            energy = self._number(path, f"energy_{key}")
            charge = self._number(path, f"charge_{key}")
            if energy is None and charge is not None and nominal:
                energy = charge * nominal
            elif charge is None and energy is not None and nominal:
                charge = energy / nominal
            size[key] = (energy, charge)
        (now_wh, _x), (full, full_ah), (design, design_ah) = size.values()
        if full and now_wh is None and percent is not None:
            now_wh = full * percent / 100

        serial = (path, text("serial_number"), text("model_name"))
        if serial not in self._facts:
            self._facts = {k: v for k, v in self._facts.items() if k[0] != path}
            self._facts[serial] = self._identify(path, volts, percent, design_ah or full_ah)
        facts = self._facts[serial]

        stop = self.fs.read_int(f"{path}/charge_control_end_threshold")
        goal = stop / 100 if stop and 0 < stop < 100 else 1.0
        level = min(1.0, now_wh / full) if full and now_wh is not None else None
        calm = self._smooth(path, status, watts)
        to_full = to_empty = whole = None
        if level is not None and status == "Charging":
            to_full = seconds_to_charge(full, level, goal, calm)
            if to_full:
                whole = seconds_to_charge(full, 0, 1, calm / speed(level))
        elif level is not None and status == "Discharging" and calm and calm > 0.3:
            to_empty = 3600 * now_wh / calm
        cells = facts["cells"]
        return {
            **facts,
            "name": path.rsplit("/", 1)[1], "model": text("model_name").strip("\0 "),
            "status": status, "percent": percent, "watts": watts, "calm": calm,
            "volts": volts, "amps": amps,
            "cell_volts": volts / cells if volts and cells else None,
            "energy": now_wh, "energy_full": full, "energy_design": design,
            "charge_full": full_ah, "charge_design": design_ah,
            "health": min(100.0, 100 * full / design) if full and design else None,
            "cycles": self.fs.read_int(f"{path}/cycle_count") or None,
            "temperature": self._number(path, "temp", unit=10),
            "charge_stop": stop,
            "to_full": to_full, "to_empty": to_empty, "whole_charge": whole,
        }
