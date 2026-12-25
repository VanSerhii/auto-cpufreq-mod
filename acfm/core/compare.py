"""Which way to control the processor is better here? Measured, not claimed."""
from dataclasses import dataclass

SAME = 0.03  # Smaller differences come and go by themselves.


@dataclass
class Result:
    answer_ms: float      # Time for a short task after a pause.
    work: float           # Finished pieces of long work in a second.
    watts: float = None
    degrees: float = None

    @property
    def joules(self):
        """Energy for one piece of long work."""
        return self.watts / self.work if self.watts and self.work else None

    @property
    def millijoules(self):
        return self.joules and 1000 * self.joules


def average(results):
    """One result from several runs."""
    def mean(name):
        values = [getattr(r, name) for r in results if getattr(r, name) is not None]
        return sum(values) / len(values) if values else None
    return Result(mean("answer_ms"), mean("work"), mean("watts"), mean("degrees"))


def better(first, second, less_is_better=True):
    """Each argument holds the values of all runs of one way. -1: the first is
    better, 1: the second, 0: no difference that every run has shown."""
    if not first or not second or None in (*first, *second):
        return 0
    low, high = (first, second) if sum(first) < sum(second) else (second, first)
    if max(low) >= min(high) or percent(sum(low), sum(high)) <= 100 * SAME:
        return 0
    return -1 if (low is first) == less_is_better else 1


def percent(first, second):
    return 100 * abs(first - second) / max(first, second)
