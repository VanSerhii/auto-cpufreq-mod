"""Times of the day with a mode of their own."""
import time
from types import SimpleNamespace


def planned(schedule, on_ac, moment):
    """The time of the schedule that is now, or None. moment is a struct_time."""
    minute = moment.tm_hour * 60 + moment.tm_min
    for rule in schedule:
        if not rule["on"] or rule["mains"] and not on_ac:
            continue
        start, end, day = rule["from"], rule["to"], moment.tm_wday
        if start < end:
            now = start <= minute < end
        else:  # Over midnight. The morning belongs to the day before.
            now = minute >= start or minute < end
            if now and minute < end:
                day = (day - 1) % 7
        if now and day in rule["days"]:
            return rule
    return None


def day_runs(settings, on_ac, day=None):
    """[(start, end, mode)] of a day in minutes, as Automatic would choose."""
    if settings["mode"] != "auto":
        return [(0, 1440, settings["mode"])]
    usual = settings["ac_profile" if on_ac else "battery_profile"]
    day = time.localtime().tm_wday if day is None else day
    runs = []
    for minute in range(0, 1440, 15):
        rule = planned(settings["schedule"], on_ac, SimpleNamespace(
            tm_hour=minute // 60, tm_min=minute % 60, tm_wday=day))
        mode = rule["profile"] if rule else usual
        if runs and runs[-1][2] == mode:
            runs[-1][1] = minute + 15
        else:
            runs.append([minute, minute + 15, mode])
    return [tuple(run) for run in runs]
