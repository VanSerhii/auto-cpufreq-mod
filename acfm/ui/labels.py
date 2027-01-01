"""Words shared by several pages. They are looked up when shown."""
from gettext import gettext as _

NO_DATA = "—"


def profile(name):
    return {
        "auto": _("Automatic"),
        "power-saver": _("Power Saver"),
        "balanced": _("Balanced"),
        "balanced-battery": _("Balanced"),
        "performance": _("Performance"),
    }.get(name, name)


def asked_by(app):
    """org.gnome.Builder: Builder"""
    return app.removesuffix(".desktop").rpartition(".")[2] or _("a program")


def reason(snapshot):
    name, asked = profile(snapshot["profile"]), snapshot.get("asked_by", "")
    return {
        "low": _("{profile}, because the battery is low"),
        "hold": _("{profile}, asked for by {app}"),
        "manual": _("{profile}, chosen by you"),
        "app": _("{profile}, because {app} is running"),
        "schedule": _("{profile}, by the schedule"),
        "ac": _("{profile}, on mains power"),
        "battery": _("{profile}, on battery"),
        "fixed": _("Frequency fixed in the expert section"),
    }.get(snapshot["reason"], "{profile}").format(
        profile=name, app=asked_by(asked) if snapshot["reason"] == "hold" else snapshot["app"])


def core_kind(name):
    return {
        "performance": _("Performance cores"),
        "efficiency": _("Efficiency cores"),
        "low-power": _("Low-power cores"),
    }.get(name, _("Cores"))


def ghz(khz):
    return f"{khz / 1e6:.2f} " + _("GHz") if khz else NO_DATA


def degrees(value):
    return f"{value:.0f} °C" if value is not None else NO_DATA


def watts(value):
    return f"{value:.1f} " + _("W") if value is not None else NO_DATA


def kibibytes(value):
    """Sizes of caches, as makers write them."""
    if value >= 1024:
        return f"{value / 1024:.4g} " + _("MB")
    return f"{value:.0f} " + _("KB")


def process(name):
    """'10 nm' in the language of the user; 'Intel 7' stays a name."""
    size, _space, unit = name.partition(" ")
    return _("{size} nm").format(size=size) if unit == "nm" else name


def purpose(letters, vendor):
    """What the letters after the number of a processor stand for."""
    if vendor == "Intel":
        found = {"T": _("Frugal, for small desktops"), "K": _("Desktop, open for overclocking"),
                 "KF": _("Desktop, open for overclocking, without graphics"),
                 "KS": _("Desktop, open for overclocking"),
                 "F": _("Desktop, without graphics"), "X": _("Workstation"),
                 "XE": _("Workstation")}.get(letters)
    else:
        found = {"X3D": _("Desktop, very large cache"), "G": _("Desktop, strong graphics"),
                 "GE": _("Frugal, for small desktops"), "F": _("Desktop, without graphics"),
                 "X": _("Fast desktop"), "XT": _("Fast desktop"), "C": _("Chromebooks")
                 }.get(letters)
    if found or not letters:
        return found or ""
    if letters[0] in "HM" or letters == "QM":
        return _("Fast laptops")
    if letters[0] in "UYPV" or letters[0] == "G" and vendor == "Intel":
        return _("Thin laptops")
    return ""


def sensor_chip(name):
    for start, title in (
            ("coretemp", _("Processor")), ("k10temp", _("Processor")),
            ("zenpower", _("Processor")), ("nvme", _("SSD")), ("drivetemp", _("Disk")),
            ("iwlwifi", _("Wi-Fi")), ("mt7", _("Wi-Fi")), ("ath", _("Wi-Fi")),
            ("rtw", _("Wi-Fi")), ("BAT", _("Battery")), ("pch_", _("Chipset")),
            ("amdgpu", _("Graphics")), ("nouveau", _("Graphics")), ("i915", _("Graphics")),
            ("xe", _("Graphics")), ("acpitz", _("Board")), ("spd5118", _("Memory")),
            ("jc42", _("Memory")), ("AC", _("Mains")), ("ucsi", _("USB-C")),
            ("r8169", _("Network")), ("controller", _("Controller of the laptop"))):
        if name.startswith(start):
            return title
    return _("Board") if name.startswith(("nct", "it8", "hp", "dell", "asus", "thinkpad",
                                          "w83", "f718")) else name


def driver_maker(name):
    """Whose chips a driver is for."""
    for start, maker in (("nct", "Nuvoton"), ("it87", "ITE"), ("f71", "Fintek"),
                         ("w83", "Winbond"), ("sch", "SMSC"), ("dme", "SMSC"),
                         ("smsc", "SMSC"), ("pc87", "National"), ("dell", "Dell"),
                         ("hp", "HP"), ("drivetemp", _("Disk"))):
        if name.startswith(start):
            return maker
    return name


def sensor_meaning(meaning):
    """(name, explanation) of an input that is known on this board."""
    supply = lambda volts: _("Power supply, right from {low} to {high} V").format(
        low=f"{volts * 0.95:.2f}", high=f"{volts * 1.05:.2f}")
    if meaning.startswith("case_fan:"):
        return _("Case fan {number}").format(number=meaning[9:]), ""
    return {
        "vcore": (_("Voltage of the processor"), _("Rises with the load, falls at rest")),
        "vtt": (_("Input and output of the processor (VTT)"), _("Usually about 1.05 V")),
        "vaxg": (_("Built-in graphics"), _("Low while the graphics rest")),
        "agent": (_("Memory controller (System Agent)"), ""),
        "soc": (_("Memory controller and graphics (SoC)"), ""),
        "chipset": (_("Chipset"), ""), "chipset_temp": (_("Chipset"), ""),
        "dram": (_("Memory modules"), _("DDR3: 1.5 V, DDR4: 1.2 V, DDR5: 1.1 V; more with XMP")),
        "3v3": ("+3.3 " + _("V"), supply(3.3)), "5v": ("+5 " + _("V"), supply(5)),
        "12v": ("+12 " + _("V"), supply(12)),
        "standby": (_("Standby 3.3 V"), _("Works even when the computer is off")),
        "standby5": (_("Standby 5 V"), _("Works even when the computer is off")),
        "vbat": (_("Battery of the BIOS"), _("Change it below about 2.7 V")),
        "chip_supply": (_("Supply of the sensor chip"), ""),
        "cpu_fan": (_("Fan of the processor"), ""),
        "cpu_fan2": (_("Second fan of the processor"), ""),
        "pump": (_("Pump of the water cooling"), ""),
        "power_fan": (_("Fan of the power supply"), ""),
        "chipset_fan": (_("Fan of the chipset"), ""),
        "vrm_fan": (_("Fan of the voltage regulators"), ""),
        "vrm": (_("Voltage regulators"), ""), "cpu": (_("Processor"), ""),
        "system": (_("Board"), "")}.get(meaning)


def sensor_label(label):
    """The same for names that the drivers give."""
    core = label.removeprefix("Core ")
    if core != label and core.isdigit():
        return _("Core {number}").format(number=core), ""
    place = label.removeprefix("Sensor ")
    if place != label and place.isdigit():
        return _("Place {number} in the drive").format(number=place), ""
    return {
        "3VSB": (_("Standby 3.3 V"), _("Works even when the computer is off")),
        "Vbat": (_("Battery of the BIOS"), _("Change it below about 2.7 V")),
        "AVCC": ("+3.3 " + _("V"), _("Supply of the sensor chip")),
        "Package id 0": (_("Whole processor"), ""),
        "Tctl": (_("Whole processor"), _("The value that controls the fan")),
        "Composite": (_("Whole drive"), ""),
        "udisks2": (_("Temperature"), _("new every ten minutes")),
        # Dell
        "Processor Fan": (_("Fan of the processor"), ""),
        "CPU Fan": (_("Fan of the processor"), ""),
        "Power Supply Fan": (_("Fan of the power supply"), ""),
        "Chipset Fan": (_("Fan of the chipset"), ""),
        "CPU": (_("Processor"), _("as the BIOS measures it")), "GPU": (_("Graphics"), ""),
        "SODIMM": (_("Memory"), "")}.get(label, (label, ""))


def sensor_kind(kind):
    return {"temp": _("Temperature"), "in": _("Voltage"), "curr": _("Current"),
            "power": _("Power draw"), "fan": _("Fan"), "fan_percent": _("Fan")}[kind]


def reading(kind, value):
    if kind == "none":
        return _("no sensor")
    if kind == "temp":
        return degrees(value)
    if kind == "fan":
        return turns(round(value))
    if kind == "fan_percent":
        return part_of_speed(value)
    if kind == "power":
        return watts(value)
    return f"{value:.2f} " + (_("V") if kind == "in" else _("A"))


def energy(value):
    return f"{value:.1f} " + _("Wh") if value is not None else NO_DATA


def little_energy(value):
    return f"{value:.{2 if value < 1 else 1}f} " + _("Wh")


def weekdays():
    return [_("Mon"), _("Tue"), _("Wed"), _("Thu"), _("Fri"), _("Sat"), _("Sun")]


def work_time(seconds):
    """Of a program: exact while it is short."""
    return (_("{count} s").format(count=round(seconds)) if seconds < 60
            else duration(seconds))


def warning(alert, program=""):
    """(title, text) of a warning of the service."""
    kind = alert["kind"]
    if kind == "hot":
        return (_("The processor is very hot"), _(
            "{value}. Check that air can get in and out.").format(value=degrees(alert["value"])))
    if kind == "fan":
        return (_("The fan has stopped"), _(
            "The processor is at {value} and the fan does not turn.").format(
                value=degrees(alert["value"])))
    text = _("{now} instead of the usual {usual}.").format(
        now=watts(alert["value"]), usual=watts(alert["usual"]))
    if program:
        text += " " + _("Most of it goes to {name}.").format(name=program)
    return _("The battery drains unusually fast"), text


def duration(seconds):
    """For forecasts, so never more exact than a minute."""
    if seconds is None:
        return NO_DATA
    minutes = max(1, round(seconds / 60))
    if minutes < 60:
        return _("{minutes} min").format(minutes=minutes)
    if minutes >= 100 * 60:
        return _("over 100 h")
    return _("{hours} h {minutes} min").format(hours=minutes // 60, minutes=minutes % 60)


def percent(value):
    return f"{value:.0f} %" if value is not None else NO_DATA


def on_off(value):
    return NO_DATA if value is None else _("On") if value else _("Off")


def battery_status(name):
    return {
        "Charging": _("Charging"),
        "Discharging": _("Discharging"),
        "Full": _("Full"),
        "Not charging": _("Not charging"),
    }.get(name, _("Unknown"))


def limits():
    """What can hold the processor back: {name: (title, explanation)}"""
    return {
        "heat": (_("Heat"), _("It protects itself from overheating")),
        "pl1": (_("Lasting power"), _("The limit for long work")),
        "pl2": (_("Short-term power"), _("The limit for the first seconds")),
        "supply": (_("Power supply of the board"), _("Current or hot voltage regulators")),
        "cores": (_("Several busy cores"), _("Normal: the top turbo is for one or two")),
        "guard": (_("Thermal guard"), _("Of this program")),
        "settings": (_("Your settings"), _("Mode, turbo or frequency")),
    }


def held_back(rows):
    """Names of the limits met in these lists, the most frequent first."""
    names = [name for held in rows for name in held or ()]
    return ", ".join(limits()[name][0] for name in
                     sorted(set(names), key=names.count, reverse=True)
                     if names.count(name) >= len(rows) / 4)


def platform(name):
    """The maker's modes for cooling, from quiet to fast."""
    return {
        "low-power": _("Saving"),
        "cool": _("Cool"),
        "quiet": _("Quiet"),
        "balanced": _("Balanced"),
        "balanced-performance": _("Lively"),
        "performance": _("Fast"),
        "max-power": _("Highest power"),
        "custom": _("Own setting of the maker"),
    }.get(name, name or NO_DATA)


def turns(value):
    return NO_DATA if value is None else _("at rest") if value == 0 else (
        _("{count} rpm").format(count=value))


def part_of_speed(value):
    """For laptops whose controller does not tell the turns."""
    return _("at rest") if value == 0 else _("about {value} %").format(value=round(value))


def fan(sample):
    """The fan in the best words that there are."""
    if sample.get("fan_percent") is not None:
        return part_of_speed(sample["fan_percent"])
    return turns(sample["fan"])


def overlooked():
    """Never called: xgettext does not see these words inside of f-strings."""
    return _("Fan"), _("Mode"), _("Current ceiling"), _("Frequency range")
