"""What a profile holds, in words. For the window and for the terminal."""
from gettext import gettext as _

from . import labels


def title(key):
    return {
        "mode": _("Mode"), "ac_profile": _("On mains power"),
        "battery_profile": _("On battery"), "turbo": _("Turbo boost"),
        "max_percent": _("Highest frequency"), "method": _("Who controls the speed"),
        "battery_percent": _("Highest frequency on battery"),
        "low_percent": _("Power Saver at a low battery"),
        "platform": _("Cooling mode of the maker"), "quick": _("Quick reaction"),
        "guard": _("Thermal guard"), "guard_limit": _("Own temperature limit"),
        "app_rules": _("Watch for programs"), "apps": _("Programs"),
        "charge_limit": _("Charge limit"), "schedule": _("Schedule"),
        "alerts": _("Warnings")}[key]


def explain(key):
    """What this setting does, whichever value it has."""
    return {
        "mode": _("Automatic follows the rules below. Any other mode stays on until you "
                  "change it."),
        "ac_profile": _("The mode that Automatic takes while the computer is plugged in."),
        "battery_profile": _("The mode that Automatic takes while the computer runs on its "
                             "battery."),
        "turbo": _("With turbo the processor runs above its normal speed for a while. "
                   "Without it the computer is cooler and quieter, but slower in heavy work."),
        "max_percent": _("The processor never runs faster than this share of its highest "
                         "frequency. Lower means cooler and slower, in every mode."),
        "battery_percent": _("The same limit while the computer runs on its battery."),
        "low_percent": _("At this charge or less the computer saves energy, whichever mode is "
                         "set. A mode that you choose after that stays."),
        "method": _("Whether the processor itself or the program decides when turbo goes "
                    "on."),
        "platform": _("How the maker's own control handles fans and power. Quiet modes let "
                      "the computer get warmer."),
        "quick": _("After waiting for a disk or the network the processor speeds up sooner. "
                   "Uses a little more power, only on mains."),
        "guard": _("Lowers the frequency step by step when the processor gets too hot."),
        "guard_limit": _("The temperature at which the thermal guard begins to work."),
        "app_rules": _("Automatic switches to Performance while a program of the list runs."),
        "apps": _("The list of programs for which Automatic switches to Performance."),
        "charge_limit": _("Charging stops here, so that the battery lasts for more years. "
                          "One charge then lasts for less time."),
        "schedule": _("Times of the day at which Automatic takes a mode of its own."),
        "alerts": _("Notifications about heat, a stopped fan and a battery that drains "
                    "fast."),
    }[key]


def part(name):
    return {
        "modes": _("Modes on mains and on battery"), "speed": _("Speed, turbo and cooling mode"),
        "guard": _("Thermal guard"), "programs": _("Programs"), "schedule": _("Schedule"),
        "battery": _("Charge limit"), "alerts": _("Warnings")}[name]


def maker_mode(name):
    return {"auto": _("Follows the mode"), "keep": _("Not touched"),
            "low-power": _("Low power"), "cool": _("Cool"), "quiet": _("Quiet"),
            "balanced": _("Balanced"), "balanced-performance": _("Balanced, faster"),
            "performance": _("Performance"), "max-power": _("Most power")}.get(name, name)


def value(key, what):
    """A short text for this value."""
    if key in ("mode", "ac_profile", "battery_profile"):
        return labels.profile(what)
    if key == "turbo":
        return {"auto": _("By mode"), "on": _("Always on"), "off": _("Always off")}[what]
    if key == "max_percent":
        return labels.percent(what)
    if key == "battery_percent":
        return labels.percent(what) if what else _("As on mains")
    if key == "low_percent":
        return _("at {value} % or less").format(value=what) if what else _("Never")
    if key == "method":
        return {"kernel": _("The processor"), "watch": _("The program")}[what]
    if key == "platform":
        return maker_mode(what)
    if key == "guard_limit":
        return labels.degrees(what) if what else _("Chosen by the program")
    if key == "charge_limit":
        return _("up to {value} %").format(value=what) if what else _("Full charge")
    if key == "apps":
        return ", ".join(what) or _("None")
    if key == "schedule":
        rules = [rule for rule in what if rule["on"]]
        return "; ".join(
            f"{rule['from'] // 60}:{rule['from'] % 60:02}–{rule['to'] // 60}:"
            f"{rule['to'] % 60:02} {labels.profile(rule['profile'])}"
            for rule in rules) or _("Empty")
    if key == "alerts":
        names = {"hot": _("Too hot"), "fan": _("Fan has stopped"),
                 "drain": _("Battery drains fast")}
        return ", ".join(names[n] for n, on in what.items() if on) or _("None")
    return labels.on_off(what)


def skipped(reason):
    return {
        "no-charge-limit": _("This computer does not allow a charge limit."),
        "no-battery": _("This computer has no battery."),
        "no-turbo": _("This processor has no turbo that can be switched."),
        "no-maker-mode": _("This computer has no cooling mode of that name."),
        "above-critical": _("Above the critical temperature of this processor. The present "
                            "limit stays."),
    }[reason]


def risk(name):
    return {
        "guard-off": _("The profile switches the thermal guard off. The processor then "
                       "protects itself only at its critical temperature."),
        "guard-later": _("The thermal guard would begin later than now, so the processor may "
                         "get hotter."),
        "slow": _("The processor would be limited to less than half of its speed. The computer "
                  "may feel slow."),
        "no-warning": _("You would no longer be warned about overheating."),
    }[name]


def handled(reason):
    """Why a line of auto-cpufreq needs no setting here."""
    return {
        "automatic": _("The program finds this by itself."),
        "by-mode": _("Set by the mode."),
        "mains-only": _("Used only on mains, to save the battery."),
        "fn-key": _("The program keeps the cooling mode that you choose with the Fn key."),
        "minimum": _("The processor chooses its lowest frequency itself. A higher one would "
                     "only heat it."),
        "no-limits": _("This computer does not let programs limit the frequency."),
    }[reason]


def recalculated(change):
    """For a limit that was in kHz in the file."""
    return _("In the file: {frequency}. For your processor this is {percent}.").format(
        frequency=labels.ghz(change.khz), percent=labels.percent(change.after or 100))


def error(problem):
    return {
        "large": _("The file is too large for a profile."),
        "text": _("The file is not a text file."),
        "unknown": _("This is not a profile of auto-cpufreq mod or auto-cpufreq."),
        "newer": _("The profile was made by a newer version. Update the program first."),
        "empty": _("The profile has no setting that this program knows."),
        "value": _("The profile has a value that is not allowed: {detail}").format(
            detail=problem.detail),
    }[problem.kind]


def ready_made(name):
    """(name, note) of the profiles that come with the program."""
    return {
        "quiet": (_("Quiet"), _("No turbo and little heat, so the fan rests. For reading and "
                                "for the night.")),
        "games": (_("Games"), _("Full speed on mains. The fan may get loud.")),
        "road": (_("On the road"), _("On battery: Power Saver and speed up to 70 %.")),
    }[name]


def responsibility():
    return _("Another person made this profile for another computer. It can make yours "
             "slower, hotter or louder, or shorten the time on battery. The program checks "
             "the values, but cannot know whether they suit your computer. The authors of the "
             "program are not liable for the results.")


def agreement():
    return _("I have looked at the changes and take full responsibility for using this "
             "profile on my computer")
