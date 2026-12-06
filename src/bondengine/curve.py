"""Benchmark curve: linear interpolation on yield, flat extrapolation."""
from __future__ import annotations

from bisect import bisect_right
from typing import Sequence


class Curve:
    def __init__(self, tenors: Sequence[float], yields: Sequence[float]):
        if not tenors or len(tenors) != len(yields):
            raise ValueError("tenors and yields must be equal-length and non-empty")
        if any(b <= a for a, b in zip(tenors, tenors[1:])):
            raise ValueError("tenors must be strictly increasing")
        self.t, self.y = list(tenors), list(yields)

    def yield_at(self, t: float) -> float:
        if t <= self.t[0]:
            return self.y[0]
        if t >= self.t[-1]:
            return self.y[-1]
        j = bisect_right(self.t, t)
        t0, t1, y0, y1 = self.t[j - 1], self.t[j], self.y[j - 1], self.y[j]
        return y0 + (y1 - y0) * (t - t0) / (t1 - t0)
