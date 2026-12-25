"""Which processor this is, in words: code name, year, process, package.

Only for showing. Nothing here decides how a processor is controlled, so one
that is newer than this table works just as well and only has no code name.
The numbers of Intel follow arch/x86/include/asm/intel-family.h of the kernel.
"""
import re

# (family, model): (code name, cores, process, year, layout of the package)
# Layout: one die; "pch" with the chipset beside it; "tiles"; "chiplets".
INTEL = {
    0x0F: ("Conroe / Merom", "Core", "65 nm", 2006, ""),
    0x17: ("Penryn / Wolfdale", "Core", "45 nm", 2008, ""),
    0x1A: ("Bloomfield", "Nehalem", "45 nm", 2008, ""),
    0x1E: ("Lynnfield / Clarksfield", "Nehalem", "45 nm", 2009, ""),
    0x25: ("Clarkdale / Arrandale", "Westmere", "32 nm", 2010, ""),
    0x2C: ("Gulftown", "Westmere", "32 nm", 2010, ""),
    0x2A: ("Sandy Bridge", "Sandy Bridge", "32 nm", 2011, ""),
    0x2D: ("Sandy Bridge-E", "Sandy Bridge", "32 nm", 2011, ""),
    0x3A: ("Ivy Bridge", "Ivy Bridge", "22 nm", 2012, ""),
    0x3E: ("Ivy Bridge-E", "Ivy Bridge", "22 nm", 2013, ""),
    0x3C: ("Haswell", "Haswell", "22 nm", 2013, ""),
    0x3F: ("Haswell-E", "Haswell", "22 nm", 2014, ""),
    0x45: ("Haswell-U", "Haswell", "22 nm", 2013, "pch"),
    0x46: ("Haswell-H", "Haswell", "22 nm", 2013, ""),
    0x3D: ("Broadwell-U", "Broadwell", "14 nm", 2014, "pch"),
    0x47: ("Broadwell-H", "Broadwell", "14 nm", 2015, ""),
    0x4F: ("Broadwell-E", "Broadwell", "14 nm", 2016, ""),
    0x4E: ("Skylake-U", "Skylake", "14 nm", 2015, "pch"),
    0x5E: ("Skylake", "Skylake", "14 nm", 2015, ""),
    0x55: ("Skylake-X / Cascade Lake", "Skylake", "14 nm", 2017, ""),
    0x8E: ("Kaby Lake-U", "Skylake", "14 nm", 2016, "pch"),
    0x9E: ("Coffee Lake", "Skylake", "14 nm", 2017, ""),
    0xA5: ("Comet Lake", "Skylake", "14 nm", 2020, ""),
    0xA6: ("Comet Lake-U", "Skylake", "14 nm", 2019, "pch"),
    0x66: ("Cannon Lake", "Palm Cove", "10 nm", 2018, "pch"),
    0x7D: ("Ice Lake", "Sunny Cove", "10 nm", 2019, "pch"),
    0x7E: ("Ice Lake-U", "Sunny Cove", "10 nm", 2019, "pch"),
    0x6A: ("Ice Lake-SP", "Sunny Cove", "10 nm", 2021, ""),
    0x8C: ("Tiger Lake-U", "Willow Cove", "10 nm", 2020, "pch"),
    0x8D: ("Tiger Lake-H", "Willow Cove", "10 nm", 2021, ""),
    0xA7: ("Rocket Lake", "Cypress Cove", "14 nm", 2021, ""),
    0x97: ("Alder Lake", "Golden Cove + Gracemont", "Intel 7", 2021, ""),
    0x9A: ("Alder Lake-P", "Golden Cove + Gracemont", "Intel 7", 2022, "pch"),
    0xBE: ("Alder Lake-N", "Gracemont", "Intel 7", 2023, "pch"),
    0xB7: ("Raptor Lake", "Raptor Cove + Gracemont", "Intel 7", 2022, ""),
    0xBA: ("Raptor Lake-P", "Raptor Cove + Gracemont", "Intel 7", 2023, "pch"),
    0xBF: ("Raptor Lake", "Raptor Cove + Gracemont", "Intel 7", 2023, ""),
    0xAA: ("Meteor Lake", "Redwood Cove + Crestmont", "Intel 4", 2023, "tiles"),
    0xAC: ("Meteor Lake", "Redwood Cove + Crestmont", "Intel 4", 2023, "tiles"),
    0xC6: ("Arrow Lake", "Lion Cove + Skymont", "TSMC N3B", 2024, "tiles"),
    0xC5: ("Arrow Lake-H", "Lion Cove + Skymont", "TSMC N3B", 2025, "tiles"),
    0xB5: ("Arrow Lake-U", "Redwood Cove + Crestmont", "Intel 3", 2025, "tiles"),
    0xBD: ("Lunar Lake", "Lion Cove + Skymont", "TSMC N3B", 2024, "tiles"),
    0xCC: ("Panther Lake", "Cougar Cove + Darkmont", "Intel 18A", 2026, "tiles"),
    0x8F: ("Sapphire Rapids", "Golden Cove", "Intel 7", 2023, "tiles"),
    0xCF: ("Emerald Rapids", "Raptor Cove", "Intel 7", 2023, "tiles"),
    0x37: ("Bay Trail", "Silvermont", "22 nm", 2013, ""),
    0x4C: ("Braswell / Cherry Trail", "Airmont", "14 nm", 2015, ""),
    0x5C: ("Apollo Lake", "Goldmont", "14 nm", 2016, ""),
    0x7A: ("Gemini Lake", "Goldmont Plus", "14 nm", 2017, ""),
    0x96: ("Elkhart Lake", "Tremont", "10 nm", 2021, "pch"),
    0x9C: ("Jasper Lake", "Tremont", "10 nm", 2021, "pch"),
}
AMD = {
    (0x10, None): ("K10", "K10", "45 nm", 2009, ""),
    (0x12, None): ("Llano", "K10", "32 nm", 2011, ""),
    (0x14, None): ("Ontario / Zacate", "Bobcat", "40 nm", 2011, ""),
    (0x15, 0x01): ("Zambezi", "Bulldozer", "32 nm", 2011, ""),
    (0x15, 0x02): ("Vishera", "Piledriver", "32 nm", 2012, ""),
    (0x15, 0x10): ("Trinity", "Piledriver", "32 nm", 2012, ""),
    (0x15, 0x13): ("Richland", "Piledriver", "32 nm", 2013, ""),
    (0x15, 0x30): ("Kaveri", "Steamroller", "28 nm", 2014, ""),
    (0x15, 0x38): ("Godavari", "Steamroller", "28 nm", 2015, ""),
    (0x15, 0x60): ("Carrizo", "Excavator", "28 nm", 2015, ""),
    (0x15, 0x65): ("Bristol Ridge", "Excavator", "28 nm", 2016, ""),
    (0x15, 0x70): ("Stoney Ridge", "Excavator", "28 nm", 2016, ""),
    (0x16, 0x00): ("Kabini", "Jaguar", "28 nm", 2013, ""),
    (0x16, 0x30): ("Beema / Mullins", "Puma", "28 nm", 2014, ""),
    (0x17, 0x01): ("Summit Ridge", "Zen", "14 nm", 2017, ""),
    (0x17, 0x08): ("Pinnacle Ridge", "Zen+", "12 nm", 2018, ""),
    (0x17, 0x11): ("Raven Ridge", "Zen", "14 nm", 2017, ""),
    (0x17, 0x18): ("Picasso", "Zen+", "12 nm", 2019, ""),
    (0x17, 0x20): ("Dali", "Zen", "14 nm", 2020, ""),
    (0x17, 0x31): ("Rome / Castle Peak", "Zen 2", "7 nm", 2019, "chiplets"),
    (0x17, 0x60): ("Renoir", "Zen 2", "7 nm", 2020, ""),
    (0x17, 0x68): ("Lucienne", "Zen 2", "7 nm", 2021, ""),
    (0x17, 0x71): ("Matisse", "Zen 2", "7 nm", 2019, "chiplets"),
    (0x17, 0x90): ("Van Gogh", "Zen 2", "7 nm", 2022, ""),
    (0x17, 0xA0): ("Mendocino", "Zen 2", "6 nm", 2022, ""),
    (0x19, 0x01): ("Milan", "Zen 3", "7 nm", 2021, "chiplets"),
    (0x19, 0x08): ("Chagall", "Zen 3", "7 nm", 2022, "chiplets"),
    (0x19, 0x11): ("Genoa", "Zen 4", "5 nm", 2022, "chiplets"),
    (0x19, 0x18): ("Storm Peak", "Zen 4", "5 nm", 2023, "chiplets"),
    (0x19, 0x21): ("Vermeer", "Zen 3", "7 nm", 2020, "chiplets"),
    (0x19, 0x44): ("Rembrandt", "Zen 3+", "6 nm", 2022, ""),
    (0x19, 0x50): ("Cezanne / Barceló", "Zen 3", "7 nm", 2021, ""),
    (0x19, 0x61): ("Raphael", "Zen 4", "5 nm", 2022, "chiplets"),
    (0x19, 0x74): ("Phoenix", "Zen 4", "4 nm", 2023, ""),
    (0x19, 0x75): ("Phoenix / Hawk Point", "Zen 4", "4 nm", 2023, ""),
    (0x19, 0x78): ("Phoenix 2", "Zen 4 + Zen 4c", "4 nm", 2023, ""),
    (0x1A, 0x02): ("Turin", "Zen 5", "4 nm", 2024, "chiplets"),
    (0x1A, 0x24): ("Strix Point", "Zen 5 + Zen 5c", "4 nm", 2024, ""),
    (0x1A, 0x44): ("Granite Ridge", "Zen 5", "4 nm", 2024, "chiplets"),
    (0x1A, 0x60): ("Krackan Point", "Zen 5 + Zen 5c", "4 nm", 2025, ""),
    (0x1A, 0x70): ("Strix Halo", "Zen 5", "4 nm", 2025, "chiplets"),
}
INTEL_MOBILE = {0x45, 0x3D, 0x4E, 0x8E, 0xA6, 0x66, 0x7D, 0x7E, 0x8C, 0x8D, 0x9A, 0xBA, 0xAA,
                0xAC, 0xC5, 0xB5, 0xBD, 0xCC, 0xBE, 0x37, 0x4C, 0x5C, 0x7A, 0x9C, 0x96}
INTEL_BIG = {0x2D, 0x3E, 0x3F, 0x4F, 0x55, 0x6A, 0x8F, 0xCF}
AMD_MOBILE = {(0x14, 0x01), (0x14, 0x02), (0x17, 0x11), (0x17, 0x18), (0x17, 0x20),
              (0x17, 0x60), (0x17, 0x68), (0x17, 0x90), (0x17, 0xA0), (0x19, 0x44),
              (0x19, 0x50), (0x19, 0x74), (0x19, 0x75), (0x19, 0x78), (0x1A, 0x24),
              (0x1A, 0x60), (0x1A, 0x70)}


def _refine(entry, model, stepping, name):
    """Some model numbers stand for several generations."""
    tenth = re.search(r"-10\d{2,3}", name)
    if model == 0x9E and stepping <= 9:
        return ("Kaby Lake", *entry[1:])
    if model == 0x9E and stepping >= 12:
        return ("Coffee Lake Refresh", *entry[1:3], 2018, entry[4])
    if model == 0x8E and stepping >= 10:
        code, year = (("Comet Lake-U", 2019) if tenth else ("Kaby Lake R", 2017)
                      if stepping == 10 else ("Whiskey Lake", 2018))
        return (code, *entry[1:3], year, entry[4])
    if model == 0x55 and stepping >= 5:
        return ("Cascade Lake", *entry[1:3], 2019, entry[4])
    return entry


def suffix(name):
    """The letters after the number: 'i5-7500T' -> 'T', 'i3-1005G1' -> 'G1'."""
    found = re.search(r"\b(?:[a-zA-Z]\d?-)?(?:\d{3,5})([A-Z][A-Z0-9]*)\b", name)
    if found:
        return found[1]
    found = re.search(r"\bAI \d+ (HX|H|U)?\b", name)
    return (found and found[1]) or ""


def identify(vendor, family, model, stepping, name):
    """All that the numbers tell; empty texts where the table has no answer."""
    family = int(family) if str(family).isdigit() else 0
    entry, letters = None, suffix(name)
    if vendor == "Intel" and family == 6:
        entry = INTEL.get(model)
        entry = entry and _refine(entry, model, stepping, name)
        mobile = model in INTEL_MOBILE or bool(
            re.match(r"(U|Y|H|M|P|QM|Q?M|V|G\d)", letters)) or bool(
            re.search(r"Core 2 \w+ [TPLU]\d", name))
        big = model in INTEL_BIG
    elif vendor in ("AMD", "Hygon"):
        entry = AMD.get((family, model)) or AMD.get((family, None)) or next(
            (v for (f, m), v in AMD.items()
             if family == f and family < 0x17 and m is not None and m >> 4 == model >> 4),
            None)
        mobile = (family, model) in AMD_MOBILE and not letters.startswith("G") or bool(
            re.match(r"(U|H|M|C\b|P)", letters))
        big = bool(re.search(r"EPYC|Threadripper", name))
    else:
        mobile = big = False
    code, core, process, year, layout = entry or ("", "", "", 0, "")
    if layout == "pch" and letters.startswith("HX"):
        layout = ""
    return {"codename": code, "architecture": core, "process": process, "year": year,
            "layout": layout, "suffix": letters,
            "kind": "server" if big else "mobile" if mobile else "desktop"}
