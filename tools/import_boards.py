#!/usr/bin/env python3
"""Makes acfm/hw/boards.py from the board database of LibreHardwareMonitor.

    tools/import_boards.py SuperIOHardware.cs Identification.cs > acfm/hw/boards.py

Both programs number the inputs of a chip in the same order, because both follow
its registers. Only the scale differs: Linux has already doubled the inputs that
are halved inside the chip.
"""
import pprint
import re
import sys

# Which part of the source describes which drivers of Linux.
PARTS = {
    "GetIteConfigurationsA": "ite-old", "GetIteConfigurationsB": "ite",
    "GetIteConfigurationsC": "ite-second", "GetNuvotonConfigurationF": "nct-old",
    "GetNuvotonConfigurationD": "nct"}
DOUBLED = {2, 3, 7, 8}  # Nuvoton, all generations. See scale_in in nct6775-core.c.
MEANINGS = (
    (r"(unused|unknown|voltage #|fan #|fan \d|temperature|vin\d|reserved)", None),
    (r"\+?3\.3v$|3vcc$|vcc3v$", "3v3"), (r"\+?5v$", "5v"), (r"\+?12v$", "12v"),
    (r"vcore$", "vcore"), (r"(cpu termination|vtt)$", "vtt"),
    (r"(dimm|dram|vdimm|cpu vddio memory|dimm a/b)$", "dram"),
    (r"(\+3v standby|\+3\.3v standby|3vsb|avsb|vsb3v)$", "standby"),
    (r"\+5v ?(sb|standby)$", "standby5"), (r"(cmos battery|vbat|battery)$", "vbat"),
    (r"(avcc3?|analog vcc)$", "chip_supply"), (r"cpu system agent$", "agent"),
    (r".*\bsoc$", "soc"), (r"(igpu.*|cpu graphics|cpu vccgt)$", "vaxg"),
    (r"(pch.*|chipset.*)", "chipset"))
FANS = (
    (r"cpu fan( #1)?$|cpu( ?#?1)?$", "cpu_fan"),
    (r"(cpu optional fan|cpu fan optional|cpu fan #2|cpu #2)", "cpu_fan2"),
    (r"(system|chassis)( fan)?$", "case_fan:1"),
    (r"(system|chassis)( fan)? #?(\d) ?$", "case_fan:{3}"),
    (r"(system|chassis)( fan)? #(\d) / pump", "pump"),
    (r"(aio pump|water ?pump|pump fan|cpu pump|w_pump).*", "pump"), (r"power fan", "power_fan"),
    (r"(chipset|pch|southbridge|northbridge) fan", "chipset_fan"), (r"(vrm|mos).*", "vrm_fan"))
TEMPS = ((r"cpu( package)?$", "cpu"), (r"(system|motherboard)$", "system"),
         (r"(vrm|mosfet).*", "vrm"), (r"(chipset|pch)$", "chipset_temp"))


def meaning(name, table):
    for pattern, result in table:
        found = re.match(pattern, name.strip().lower())
        if found:
            return result and result.format(*[None], *found.groups())
    return None


def models(text):
    """{Model: [names in the DMI tables]}"""
    found, names = {}, []
    for line in text[text.index("GetModel("):].splitlines():
        name = re.search(r'name\.(?:Equals|StartsWith)\("([^"]+)"', line)
        model = re.search(r"return Model\.(\w+);", line)
        if name:
            names.append(name[1])
        elif model:
            found.setdefault(model[1], []).extend(names)
            names = []
    return found


def layouts(text, part):
    """(maker, [models], lines) of each board in one function."""
    start = re.search(rf"private static void {part}\b", text).start()
    end = text.index("\n    }\n", start)
    maker, names, lines, level = "", [], [], None
    for line in text[start:end].splitlines():
        found = re.match(r"\s*case Manufacturer\.(\w+)", line)
        if found:
            maker, names, lines = found[1], [], []
        found = re.match(r"( *)case Model\.(\w+)", line)
        if found and (level is None or level == len(found[1])):
            level = len(found[1])
            names.append(found[2])
        elif re.match(r"\s*default:", line) and names == []:
            continue
        elif level is not None and re.match(rf" {{{level + 4}}}break;", line):
            if names:
                yield maker, names, lines
            names, lines = [], []
        elif names:
            lines.append(line)


def certain(lines):
    """Without the parts that hold only under a condition."""
    skip = None
    for line in lines:
        indent = len(line) - len(line.lstrip())
        if skip is not None and line.strip():
            if indent > skip or line.strip() in "{}" or re.match(r"\s*else\b", line):
                continue
            skip = None
        if re.match(r"\s*(if|switch) \(", line):
            skip = indent
        elif line.strip():
            yield line


def read(lines, kind):
    if any("index" in line for line in lines):
        return None  # Two chips, and Linux does not tell which one is the first.
    found, lines = {}, list(certain(lines))
    for line in lines:
        fans = re.search(r"fan(?:Control)?Names = \[(.+)\]", line)
        if fans and any(re.search(r"new Fan\(fan(Control)?Names\[i\], i\)", x) for x in lines):
            for number, name in enumerate(re.findall(r'"([^"]*)"', fans[1]), 1):
                if meaning(name, FANS) and f"fan{number}" not in found:
                    found[f"fan{number}"] = (meaning(name, FANS), 1)
    for line in lines:
        line = line.split("//")[0]
        volt = re.search(r'new Voltage\("([^"]+)", (\d+)((?:, [\d.]+f?)*)(, true)?\)', line)
        fan = re.search(r'new Fan\("([^"]+)", (\d+)\)', line)
        temp = re.search(r'new Temperature\("([^"]+)", (\d+)\)', line)
        if volt and not volt[4]:
            number = int(volt[2])
            ri, rf, vf = ([float(n.strip(" f")) for n in volt[3].split(",") if n.strip()]
                          + [0, 1, 0])[:3] if volt[3] else (0, 1, 0)
            name = meaning(volt[1], MEANINGS)
            if kind.startswith("ite") and number > 8:
                continue  # Another register there.
            if name and not vf and rf:
                factor = 1 + ri / rf
                if kind.startswith("nct") and number in DOUBLED:
                    factor /= 2
                found[f"in{number}"] = (name, round(factor, 4))
        elif fan and meaning(fan[1], FANS):
            found[f"fan{int(fan[2]) + 1}"] = (meaning(fan[1], FANS), 1)
        elif temp and kind.startswith("ite") and meaning(temp[1], TEMPS):
            found[f"temp{int(temp[2]) + 1}"] = (meaning(temp[1], TEMPS), 1)
    return found


def main():
    boards, names = (open(p, encoding="utf-8-sig").read() for p in sys.argv[1:3])
    known, result, seen = models(names), {}, {}
    for part, kind in PARTS.items():
        for maker, group, lines in layouts(boards, part):
            layout = read(lines, kind)
            if not layout:
                continue
            key = seen.setdefault(repr(sorted(layout.items())), len(seen))
            for model in group:
                for name in known.get(model, ()):
                    result.setdefault((maker.lower(), kind), {})[name.lower()] = key
    shapes = [dict(eval(text)) for text in seen]
    print('''"""How the inputs of sensor chips are connected on known boards. Generated by
tools/import_boards.py from LibreHardwareMonitor, do not edit.

This Source Code Form is subject to the terms of the Mozilla Public License,
v. 2.0. If a copy of the MPL was not distributed with this file, you can obtain
one at https://mozilla.org/MPL/2.0/.
Copyright (C) LibreHardwareMonitor and Contributors.
Partial Copyright (C) Michael Möller and Contributors.
https://github.com/LibreHardwareMonitor/LibreHardwareMonitor
"""
''')
    print("# {input of Linux: (meaning, factor)}")
    print("LAYOUTS =", pprint.pformat(shapes, width=95, compact=True))
    print("\n# {(maker, kind of chip): {name of the board: index in LAYOUTS}}")
    print("BOARDS =", pprint.pformat(result, width=95))


if __name__ == "__main__":
    main()
