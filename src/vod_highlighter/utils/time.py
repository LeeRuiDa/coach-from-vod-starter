from __future__ import annotations

from dataclasses import dataclass


def clamp(t: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, t))


@dataclass(frozen=True)
class Interval:
    """Half-open interval [start, end] in seconds."""

    start: float
    end: float

    def duration(self) -> float:
        return max(0.0, self.end - self.start)
