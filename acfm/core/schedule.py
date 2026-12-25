"""Times of the day with a mode of their own."""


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
