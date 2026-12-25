"""Keeps one CPU busy for the stress test: burn.py SECONDS PARENT_PID [check|bench]

With "check" it also compares its results, and ends with code 3 after a wrong one:
an overclocked processor often miscalculates before it crashes.

It stops by itself at the deadline, and at once when the window is gone, so a
crash can never leave the processor under load.
"""
import hashlib
import json
import os
import sys
import time


def work(data):
    """The same result every time, unless the processor makes a mistake."""
    value = 1.0001
    for _ in range(60_000):
        value = (value * 1.000001) % 997.0
    digest = data
    for _ in range(12):  # Wide vector units; far more heat than plain Python.
        digest = hashlib.sha512(digest + data).digest()
    return value, digest


def check(seconds, parent):
    os.nice(10)
    deadline = time.monotonic() + seconds
    data = bytes(range(256)) * 4096
    right = work(data)
    while time.monotonic() < deadline and os.getppid() == parent:
        if work(data) != right:
            return 3
    return 0


def bench(seconds, parent):
    """Half of the time short tasks with pauses, half of it without. Prints the
    time of a short task and the number of tasks in a second."""
    def task():
        value = 1.0001
        for _ in range(400_000):
            value = (value * 1.000001) % 997.0

    half = time.monotonic() + seconds / 2
    times, done = [], 0
    while time.monotonic() < half and os.getppid() == parent:
        time.sleep(0.45)
        start = time.perf_counter()
        task()
        times.append(time.perf_counter() - start)
    start = time.monotonic()
    while time.monotonic() < half + seconds / 2 and os.getppid() == parent:
        task()
        done += 1
    print(json.dumps({"ms": 1000 * sum(times) / max(1, len(times)),
                      "work": done / (time.monotonic() - start)}))


def main(seconds, parent):
    os.nice(10)  # The desktop must stay usable.
    deadline = time.monotonic() + seconds
    value = 1.0001
    while time.monotonic() < deadline and os.getppid() == parent:
        for _ in range(200_000):
            value = (value * 1.000001) % 997.0


if __name__ == "__main__":
    if sys.argv[3:] == ["check"]:
        sys.exit(check(float(sys.argv[1]), int(sys.argv[2])))
    if sys.argv[3:] == ["bench"]:
        bench(float(sys.argv[1]), int(sys.argv[2]))
        sys.exit()
    main(float(sys.argv[1]), int(sys.argv[2]))
