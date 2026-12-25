"""The long memory of the service: every five minutes of the last weeks, the wear
of the battery, and what each mode has used on battery.

It holds readings of the computer only, never names of programs.
"""
import logging
import os
import sqlite3
import time

log = logging.getLogger("auto-cpufreq-mod")

STEP = 300                  # Seconds in one row.
KEEP_ROWS, KEEP_RUNS = 35 * 86400, 60 * 86400
RANGES = {"day": (86400, STEP), "week": (7 * 86400, 3600), "month": (30 * 86400, 4 * 3600)}
LONGEST_TICK = 10           # After a longer gap the computer slept.
BANDS = (5, 15, 30, 60)     # Percent of all that the processor could do.
ENOUGH = 600                # Seconds of a mode at one amount of work.
SCHEMA = """
create table if not exists rows (start integer primary key, seconds real, away real,
  temperature real, hottest real, power real, load real, percent real, draw real,
  profile text);
create table if not exists runs (day integer, profile text, band integer, seconds real,
  wh real, primary key (day, profile, band));
create table if not exists wear (day integer, battery text, full real, design real,
  cycles integer, primary key (battery, day));
"""
COLUMNS = ("start", "seconds", "away", "temperature", "hottest", "power", "load",
           "percent", "draw", "profile")


class Mean:
    def __init__(self):
        self.total = self.seconds = 0.0

    def add(self, value, seconds):
        if value is not None:
            self.total += value * seconds
            self.seconds += seconds

    @property
    def value(self):
        return self.total / self.seconds if self.seconds else None


class Bucket:
    """The five minutes that are not over yet."""

    def __init__(self, start):
        self.start, self.seconds, self.away = start, 0.0, 0.0
        self.temperature, self.power, self.load, self.draw = (Mean() for _i in range(4))
        self.hottest = self.percent = None
        self.profiles, self.runs = {}, {}  # runs: {(profile, band): [seconds, Wh]}

    def row(self):
        return (self.start, self.seconds, self.away, self.temperature.value, self.hottest,
                self.power.value, self.load.value, self.percent, self.draw.value,
                max(self.profiles, key=self.profiles.get, default=""))


def work(sample, max_khz):
    """Percent of all that the processor could do. Unlike the load it does not grow
    only because the processor runs slower."""
    speeds = list(sample["core_khz"].values())
    speed = sum(speeds) / len(speeds) / max_khz if speeds and max_khz else 1
    return (sample["load"] or 0) * min(1, speed)


def discharging(batteries):
    """Watts that leave the batteries now, or None."""
    used = [b["watts"] for b in batteries if b["status"] == "Discharging" and b["watts"]]
    return sum(used) if used else None


class Journal:
    def __init__(self, path, wall=time.time):
        self.path, self.wall = path, wall
        self.bucket, self._last, self._wear_day, self._usual = None, None, None, (None, None)
        self.base = self._open()

    def _open(self):
        for attempt in (1, 2):
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                os.close(os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600))
                base = sqlite3.connect(self.path)
                base.executescript(SCHEMA)
                return base
            except (sqlite3.Error, OSError) as error:
                log.warning("The history cannot be opened: %s", error)
                if attempt == 1 and isinstance(error, sqlite3.DatabaseError):
                    self.path.unlink(missing_ok=True)  # Damaged. Begin a new one.
        base = sqlite3.connect(":memory:")
        base.executescript(SCHEMA)
        return base

    def _write(self, *commands):
        try:
            with self.base:
                for command, values in commands:
                    self.base.execute(command, values)
        except sqlite3.Error as error:
            log.warning("The history was not saved: %s", error)

    def _ask(self, command, values=()):
        try:
            return self.base.execute(command, values).fetchall()
        except sqlite3.Error as error:
            log.warning("The history cannot be read: %s", error)
            return []

    # ---- writing ---------------------------------------------------------

    def add(self, sample, profile, max_khz):
        """One reading. The time since the last one counts for it."""
        now = self.wall()
        passed, self._last = now - self._last if self._last else 0, now
        start = int(now // STEP * STEP)
        if self.bucket and self.bucket.start != start:
            self._close()
        self.bucket = self.bucket or Bucket(start)
        if not 0 < passed <= LONGEST_TICK:
            return
        profile = profile.replace("-battery", "")
        bucket, draw = self.bucket, discharging(sample["batteries"])
        bucket.seconds += passed
        bucket.temperature.add(sample["temperature"], passed)
        bucket.power.add(sample["power"], passed)
        bucket.load.add(sample["load"], passed)
        bucket.draw.add(draw, passed)
        bucket.profiles[profile] = bucket.profiles.get(profile, 0) + passed
        if not sample["on_ac"]:
            bucket.away += passed
        if sample["temperature"] is not None:
            bucket.hottest = max(bucket.hottest or 0, sample["temperature"])
        levels = [b["percent"] for b in sample["batteries"] if b["percent"] is not None]
        if levels:
            bucket.percent = sum(levels) / len(levels)
        if draw and not sample["on_ac"]:
            band = sum(work(sample, max_khz) >= edge for edge in BANDS)
            run = bucket.runs.setdefault((profile, band), [0.0, 0.0])
            run[0] += passed
            run[1] += draw * passed / 3600
        self._note_wear(sample["batteries"], int(now // 86400))

    def _close(self):
        bucket, self.bucket = self.bucket, None
        if not bucket or bucket.seconds < 1:
            return
        day = bucket.start // 86400
        self._write(
            (f"insert or replace into rows values ({','.join('?' * len(COLUMNS))})",
             bucket.row()),
            *(("insert into runs values (?,?,?,?,?) on conflict (day, profile, band) do "
               "update set seconds = seconds + excluded.seconds, wh = wh + excluded.wh",
               (day, profile, band, seconds, wh))
              for (profile, band), (seconds, wh) in bucket.runs.items()),
            ("delete from rows where start < ?", (bucket.start - KEEP_ROWS,)),
            ("delete from runs where day < ?", (day - KEEP_RUNS // 86400,)))

    def _note_wear(self, batteries, day):
        if self._wear_day == day:
            return
        self._wear_day = day
        for battery in batteries:
            if battery["energy_full"] and battery["energy_design"]:
                self._write(("insert or ignore into wear values (?,?,?,?,?)", (
                    day, f"{battery['name']} {battery['model']}".strip(),
                    battery["energy_full"], battery["energy_design"], battery["cycles"])))

    def clear(self):
        self.bucket, self._wear_day, self._usual = None, None, (None, None)
        self._write(*((f"delete from {name}", ()) for name in ("rows", "runs", "wear")))

    def close(self):
        self._close()
        self.base.close()

    # ---- reading ---------------------------------------------------------

    def rows(self, name):
        """[{start, temperature, ...}] of the last day, week or month."""
        length, step = RANGES[name]
        since = self.wall() - length
        found = self._ask(
            "select start / ? * ? as slot, sum(seconds), sum(away),"
            " sum(temperature * seconds) / sum(case when temperature is null then null"
            " else seconds end), max(hottest),"
            " sum(power * seconds) / sum(case when power is null then null else seconds end),"
            " sum(load * seconds) / sum(seconds),"
            " avg(percent),"
            " sum(draw * away) / sum(case when draw is null then null else away end), profile"
            " from rows where start >= ? group by slot order by slot", (step, step, since))
        rows = [dict(zip(COLUMNS, row)) for row in found]
        if self.bucket and self.bucket.seconds > 20 and name == "day":
            rows.append(dict(zip(COLUMNS, self.bucket.row())))
        return rows

    def wear(self):
        """The last value of each month: [{battery, month, health, full, cycles}]."""
        months = {}
        for day, battery, full, design, cycles in self._ask(
                "select day, battery, full, design, cycles from wear order by day"):
            month = time.strftime("%Y-%m", time.gmtime(day * 86400))
            months[battery, month] = {
                "battery": battery, "month": month, "full": full, "cycles": cycles,
                "health": min(100.0, 100 * full / design)}
        return list(months.values())

    def _runs(self, days):
        """{(profile, band): (seconds, Wh)} on battery."""
        since = int(self.wall() // 86400) - days + 1
        return {(p, b): (s, wh) for p, b, s, wh in self._ask(
            "select profile, band, sum(seconds), sum(wh) from runs where day >= ? "
            "group by profile, band", (since,))}

    def modes(self, days):
        """{profile: {seconds, watts}} on battery."""
        found = {}
        for (profile, _band), (seconds, wh) in self._runs(days).items():
            whole = found.setdefault(profile, [0.0, 0.0])
            whole[0] += seconds
            whole[1] += wh
        return {p: {"seconds": s, "watts": 3600 * wh / s}
                for p, (s, wh) in found.items() if s >= 60}

    def gain(self, days, profile="power-saver", other="balanced"):
        """How much longer one mode lasted than the other would have.

        Only moments with the same amount of work are compared, or the quiet
        evening of one mode would win over the busy morning of the other.
        """
        usual, now = self._runs(60), self._runs(days)
        total = same = energy = instead = 0.0
        for (name, band), (seconds, wh) in now.items():
            if name != profile:
                continue
            total += seconds
            known, spent = usual.get((other, band), (0, 0))
            if known >= ENOUGH:
                same += seconds
                energy += wh
                instead += spent / known * seconds
        measured = sum(s for (name, _b), (s, _wh) in usual.items() if name == other)
        result = {"used": total, "other": measured, "seconds": None}
        if total >= ENOUGH and same >= total / 2 and instead:
            result["seconds"] = same * (1 - energy / instead)
        return result

    def usual_draw(self):
        """Watts on battery in the last two weeks; None before the first hour."""
        now = self.wall()
        if self._usual[0] is None or now - self._usual[0] > 600:
            seconds = wh = 0.0
            for (_p, _b), (s, w) in self._runs(14).items():
                seconds, wh = seconds + s, wh + w
            self._usual = now, 3600 * wh / seconds if seconds >= 3600 else None
        return self._usual[1]

    def read(self, name):
        days = max(1, RANGES[name][0] // 86400)
        return {"range": name, "step": RANGES[name][1], "until": self.wall(),
                "since": self.wall() - RANGES[name][0], "rows": self.rows(name),
                "wear": self.wear(), "modes": self.modes(days), "gain": self.gain(days),
                "usual": self.usual_draw()}
