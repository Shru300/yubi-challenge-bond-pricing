"""Bond term sheet + pricing analytics (street convention, price per 100 face)."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date
from typing import FrozenSet, Tuple

from .daycount import DayCount, year_fraction
from .schedule import BusinessDayConvention, Period, build_schedule
from .solver import solve_decreasing

_FIXED_PERIOD = (DayCount.THIRTY_360_US, DayCount.THIRTY_E_360, DayCount.ACT_ACT_ICMA)


@dataclass(frozen=True)
class Analytics:
    clean: float
    dirty: float
    accrued: float
    modified_duration: float
    dv01: float            # price change per 1bp, per 100 face
    convexity: float


@dataclass(frozen=True)
class Bond:
    bond_id: str
    coupon_rate: float                      # annual, decimal (0.07 = 7%)
    frequency: int
    issue_date: date
    maturity_date: date
    day_count: DayCount = DayCount.THIRTY_360_US
    bdc: BusinessDayConvention = BusinessDayConvention.MODIFIED_FOLLOWING
    eom: bool = False
    redemption: float = 100.0
    holidays: FrozenSet[date] = frozenset()
    periods: Tuple[Period, ...] = field(init=False, repr=False, compare=False)
    cashflows: Tuple[float, ...] = field(init=False, repr=False, compare=False)
    _full: Tuple[float, ...] = field(init=False, repr=False, compare=False)
    _ends: Tuple[date, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.coupon_rate < 0 or self.redemption <= 0:
            raise ValueError("coupon must be >= 0 and redemption > 0")
        per = build_schedule(self.issue_date, self.maturity_date, self.frequency,
                             self.eom, self.bdc, self.holidays)
        f, dc = self.frequency, self.day_count
        cfs, full = [], []
        for p in per:
            regular = p.accrual_start == p.notional_start
            if regular and dc in _FIXED_PERIOD:
                cfs.append(100.0 * self.coupon_rate / f)
                full.append(1.0 / f)
            else:
                yf = year_fraction(dc, p.accrual_start, p.accrual_end, p.notional_start, p.notional_end, f)
                cfs.append(100.0 * self.coupon_rate * yf)
                full.append(yf)
        object.__setattr__(self, "periods", per)
        object.__setattr__(self, "cashflows", tuple(cfs))
        object.__setattr__(self, "_full", tuple(full))
        object.__setattr__(self, "_ends", tuple(p.accrual_end for p in per))

    # ---- settlement state -------------------------------------------------
    def _state(self, settle: date):
        if settle < self.issue_date or settle >= self.maturity_date:
            raise ValueError(f"settlement {settle} outside [{self.issue_date}, {self.maturity_date})")
        i = bisect_right(self._ends, settle)          # first period ending strictly after settle
        p = self.periods[i]
        elapsed = year_fraction(self.day_count, p.accrual_start, settle,
                                p.notional_start, p.notional_end, self.frequency)
        w = min(1.0, max(0.0, 1.0 - elapsed / self._full[i]))
        return i, 100.0 * self.coupon_rate * elapsed, w

    def accrued_interest(self, settle: date) -> float:
        return self._state(settle)[1]

    # ---- core math --------------------------------------------------------
    def _price_deriv(self, y: float, i: int, w: float) -> Tuple[float, float]:
        """Dirty price and dP/dy. Final-period uses simple interest (SIFMA/street)."""
        f = self.frequency
        cfs = self.cashflows
        n = len(cfs) - i
        red = self.redemption
        if n == 1:
            c = cfs[i] + red
            d = 1.0 + w * y / f
            return c / d, -c * (w / f) / (d * d)
        base = 1.0 + y / f
        if base <= 0.0:
            raise ValueError("yield too negative")
        v = 1.0 / base
        p = dp = 0.0
        last = n - 1
        for k in range(n):
            c = cfs[i + k] + (red if k == last else 0.0)
            t = w + k
            pv = c * v ** t
            p += pv
            dp -= pv * t / (f * base)
        return p, dp

    def dirty_price(self, y: float, settle: date) -> float:
        i, _, w = self._state(settle)
        return self._price_deriv(y, i, w)[0]

    def clean_price(self, y: float, settle: date) -> float:
        i, acc, w = self._state(settle)
        return self._price_deriv(y, i, w)[0] - acc

    def yield_from_clean(self, clean: float, settle: date) -> float:
        if clean <= 0:
            raise ValueError("clean price must be positive")
        i, acc, w = self._state(settle)
        target = clean + acc
        f = self.frequency
        fn = lambda y: (lambda pd: (pd[0] - target, pd[1]))(self._price_deriv(y, i, w))
        lo = max(-0.9 * f, -0.5)      # yields below -50% are rejected as unattainable
        hi = 1.0
        while fn(hi)[0] > 0.0:
            hi *= 2.0
            if hi > 1e3:
                raise ValueError("price unattainable: yield above 100000%")
        return solve_decreasing(fn, lo, hi, x0=max(self.coupon_rate, 1e-4))

    def analytics(self, y: float, settle: date) -> Analytics:
        i, acc, w = self._state(settle)
        p, dp = self._price_deriv(y, i, w)
        h = 1e-5
        d2 = (self._price_deriv(y + h, i, w)[1] - self._price_deriv(y - h, i, w)[1]) / (2 * h)
        return Analytics(clean=p - acc, dirty=p, accrued=acc,
                         modified_duration=-dp / p, dv01=-dp * 1e-4, convexity=d2 / p)
