"""Readings since the window was opened, for the report and the CSV file."""
import csv
import io
import time
from collections import deque

COLUMNS = ("temperature", "power", "load", "average_khz", "fastest_khz")


def flatten(snapshot):
    sample = snapshot["sample"]
    speeds = list(sample["core_khz"].values())
    return {
        "temperature": sample["temperature"], "power": sample["power"],
        "load": sample["load"],
        "average_khz": sum(speeds) / len(speeds) if speeds else None,
        "fastest_khz": max(speeds, default=None),
    }


class History:
    def __init__(self, size=7200):
        self.rows = deque(maxlen=size)

    def add(self, snapshot, now=None):
        self.rows.append({
            "time": now if now is not None else time.time(),
            "mode": snapshot["mode"], "profile": snapshot["profile"],
            **flatten(snapshot)})

    def summary(self, column, since=0):
        """(lowest, average, highest), or None without readings."""
        values = [r[column] for r in self.rows
                  if r["time"] >= since and r[column] is not None]
        if not values:
            return None
        return min(values), sum(values) / len(values), max(values)

    def to_csv(self):
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["time", "mode", "profile", "temperature_c", "power_w",
                         "load_percent", "average_mhz", "fastest_mhz"])
        for row in self.rows:
            values = [row["temperature"], row["power"], row["load"],
                      *(row[k] and row[k] / 1000 for k in COLUMNS[3:])]
            writer.writerow([
                time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(row["time"])),
                row["mode"], row["profile"],
                *("" if v is None else f"{v:.1f}" for v in values)])
        return out.getvalue()
