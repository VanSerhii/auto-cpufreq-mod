"""Times of the day with a mode of their own."""
import time
from gettext import gettext as _
from types import SimpleNamespace

from gi.repository import Adw, Gtk

from ..core.schedule import planned
from . import labels
from .art import Canvas, fade, mode_color, rounded

STEP = 30  # Minutes between the choices.
NIGHT = {"on": True, "from": 22 * 60, "to": 7 * 60, "days": list(range(7)),
         "profile": "power-saver", "mains": False}
WORK = {"on": True, "from": 9 * 60, "to": 17 * 60, "days": list(range(5)),
        "profile": "balanced", "mains": False}


def clock(minute):
    return f"{minute // 60}:{minute % 60:02}"


def days_text(days):
    names = labels.weekdays()
    return (_("every day") if len(days) == 7 else _("on working days") if days == [0, 1, 2, 3, 4]
            else _("at the weekend") if days == [5, 6] else ", ".join(names[d] for d in days)
            or _("on no day"))


class WeekPlan(Canvas):
    """The week as seven lines, coloured where the schedule decides."""

    __gtype_name__ = "AcfmWeekPlan"

    def __init__(self):
        super().__init__(height=232, min_width=300)
        self.runs = []

    def update(self, schedule):
        self.runs = []  # (day, first minute, last minute, profile)
        for day in range(7):
            for minute in range(0, 1440, 15):
                rule = planned(schedule, True, SimpleNamespace(
                    tm_hour=minute // 60, tm_min=minute % 60, tm_wday=day))
                if not rule:
                    continue
                last = self.runs[-1] if self.runs else None
                if last and last[0] == day and last[2] == minute and last[3] == rule["profile"]:
                    last[2] += 15
                else:
                    self.runs.append([day, minute, minute + 15, rule["profile"]])
        self.queue_draw()

    def draw(self, paint, width, height):
        left, right, top, line = 52, width - 18, 26, 26
        x_of = lambda minute: left + (right - left) * minute / 1440
        today, now = time.localtime(), time.localtime()
        for hour in range(0, 25, 3 if width > 520 else 6):
            x = x_of(hour * 60)
            paint.line(x, top - 4, x, top + 7 * line, fade(paint.ink, 0.08))
            paint.text(f"{hour % 24}:00", x, 4, 8.5, paint.dim, 400, 0.5)
        for day, name in enumerate(labels.weekdays()):
            y, current = top + day * line, day == today.tm_wday
            paint.text(name, 14, y + 10 - 7 * paint.text_scale, 9.5,
                       paint.ink if current else paint.dim, 600 if current else 400)
            paint.fill(rounded(left, y + 3, right - left, line - 9, 5), fade(paint.ink, 0.07))
        for day, start, end, name in self.runs:
            paint.fill(rounded(x_of(start), top + day * line + 3, x_of(end) - x_of(start),
                               line - 9, 5), mode_color(paint, name))
        x, y = x_of(now.tm_hour * 60 + now.tm_min), top + now.tm_wday * line
        paint.line(x, y, x, y + line - 3, paint.ink, 2)
        x = left
        for name in sorted({run[3] for run in self.runs}):
            paint.dot(x + 5, top + 7 * line + 13, 4, mode_color(paint, name))
            x += 30 + paint.text(labels.profile(name), x + 14, top + 7 * line + 5, 9,
                                 paint.dim)[0]


class ScheduleGroup(Adw.PreferencesGroup):
    def __init__(self, save):
        super().__init__(title=_("Schedule"), description=_(
            "For Automatic: at these times this mode is on. A listed program still comes "
            "first."))
        self.save, self.schedule, self.rows, self.quiet = save, None, [], False
        self.plan = WeekPlan()
        self.plan.set_margin_top(8)
        self.plan.set_margin_bottom(6)
        self.card = Gtk.Box(css_classes=["card"], margin_top=12)
        self.card.append(self.plan)
        self.add(self.card)
        self.more = Adw.ButtonRow(title=_("Add a time"), start_icon_name="list-add-symbolic") \
            if hasattr(Adw, "ButtonRow") else Adw.ActionRow(
                title=_("Add a time"), activatable=True)
        self.more.connect("activated", self._on_add)

    def show_schedule(self, schedule):
        if schedule == self.schedule:
            return
        self.schedule = [dict(rule) for rule in schedule]
        for row in self.rows:
            self.remove(row)
        if self.more.get_parent():
            self.remove(self.more)
        self.quiet = True
        self.rows = [self._row(index, rule) for index, rule in enumerate(self.schedule)]
        self.quiet = False
        for row in self.rows:
            self.add(row)
        self.add(self.more)
        self._refresh()

    def _refresh(self):
        self.card.set_visible(bool(self.schedule))
        self.more.set_sensitive(len(self.schedule) < 12)
        self.plan.update(self.schedule)
        for row, rule in zip(self.rows, self.schedule):
            row.set_title(f"{clock(rule['from'])} – {clock(rule['to'])}")
            row.set_subtitle(", ".join(filter(None, (
                labels.profile(rule["profile"]), days_text(rule["days"]),
                _("only on mains") if rule["mains"] else ""))))

    def _send(self):
        if not self.quiet:
            self._refresh()
            self.save(schedule=[dict(rule) for rule in self.schedule])

    def _row(self, index, rule):
        row = Adw.ExpanderRow(show_enable_switch=True, enable_expansion=rule["on"])

        def change(key, value):
            if not self.quiet:
                rule[key] = value
                self._send()

        row.connect("notify::enable-expansion",
                    lambda r, _p: change("on", r.get_enable_expansion()))
        for key, title in (("from", _("From")), ("to", _("Until"))):
            minutes = sorted({*range(0, 1440, STEP), rule[key]})
            pick = Adw.ComboRow(title=title, model=Gtk.StringList.new(
                [clock(m) for m in minutes]), selected=minutes.index(rule[key]))
            pick.connect("notify::selected", lambda r, _p, k=key, m=minutes: change(
                k, m[r.get_selected()]))
            row.add_row(pick)
        days = Adw.ActionRow(title=_("Days"))
        line = Gtk.Box(spacing=4, margin_top=8, margin_bottom=8)
        for day, name in enumerate(labels.weekdays()):
            button = Gtk.ToggleButton(label=name, active=day in rule["days"],
                                      css_classes=["flat", "acfm-day"])
            button.connect("toggled", lambda b, d=day: change("days", sorted(
                set(rule["days"]) | {d} if b.get_active() else set(rule["days"]) - {d})))
            line.append(button)
        days.add_suffix(line)
        row.add_row(days)
        profiles = ("power-saver", "balanced", "performance")
        mode = Adw.ComboRow(title=_("Mode"), model=Gtk.StringList.new(
            [labels.profile(p) for p in profiles]), selected=profiles.index(rule["profile"]))
        mode.connect("notify::selected", lambda r, _p: change(
            "profile", profiles[r.get_selected()]))
        row.add_row(mode)
        mains = Adw.SwitchRow(title=_("Only on mains power"), active=rule["mains"])
        mains.connect("notify::active", lambda r, _p: change("mains", r.get_active()))
        row.add_row(mains)
        remove = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                            tooltip_text=_("Remove this time"), css_classes=["flat"])
        remove.connect("clicked", lambda _b: self._on_remove(index))
        row.add_suffix(remove)
        return row

    def _on_add(self, _row):
        new = WORK if any(r["from"] > r["to"] for r in self.schedule) else NIGHT
        self.save(schedule=[*self.schedule, {**new, "days": list(new["days"])}])

    def _on_remove(self, index):
        self.save(schedule=self.schedule[:index] + self.schedule[index + 1:])
