"""Coupon schedule generation: backward from maturity, EOM rule, business-day adjustment."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from typing import FrozenSet, Tuple


class BusinessDayConvention(str, Enum):
    NONE = "NONE"
    FOLLOWING = "FOLLOWING"
    PRECEDING = "PRECEDING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"


@dataclass(frozen=True)
class Period:
    accrual_start: date      # unadjusted
    accrual_end: date        # unadjusted
    notional_start: date     # start of the full regular period (differs from accrual_start on a stub)
    notional_end: date
    payment_date: date       # business-day adjusted


def add_months(d: date, n: int, eom: bool = False) -> date:
    total = d.year * 12 + (d.month - 1) + n
    y, m = divmod(total, 12)
    m += 1
    last = calendar.monthrange(y, m)[1]
    is_month_end = d.day == calendar.monthrange(d.year, d.month)[1]
    return date(y, m, last if (eom and is_month_end) else min(d.day, last))


def _is_bday(d: date, holidays: FrozenSet[date]) -> bool:
    return d.weekday() < 5 and d not in holidays


def _following(d: date, h: FrozenSet[date]) -> date:
    while not _is_bday(d, h):
        d += timedelta(days=1)
    return d


def _preceding(d: date, h: FrozenSet[date]) -> date:
    while not _is_bday(d, h):
        d -= timedelta(days=1)
    return d


def adjust(d: date, bdc: BusinessDayConvention, holidays: FrozenSet[date] = frozenset()) -> date:
    if bdc is BusinessDayConvention.NONE:
        return d
    if bdc is BusinessDayConvention.FOLLOWING:
        return _following(d, holidays)
    if bdc is BusinessDayConvention.PRECEDING:
        return _preceding(d, holidays)
    f = _following(d, holidays)
    return _preceding(d, holidays) if f.month != d.month else f


def build_schedule(
    issue: date,
    maturity: date,
    freq: int,
    eom: bool = False,
    bdc: BusinessDayConvention = BusinessDayConvention.MODIFIED_FOLLOWING,
    holidays: FrozenSet[date] = frozenset(),
) -> Tuple[Period, ...]:
    """Dates are generated backward from maturity (anchored on maturity, never iteratively,
    so there is no month-end drift). A short first period becomes a stub."""
    if freq not in (1, 2, 3, 4, 6, 12):
        raise ValueError(f"unsupported frequency {freq}")
    if issue >= maturity:
        raise ValueError("issue date must be before maturity")
    step = 12 // freq
    ends = [maturity]
    k = 1
    while True:
        nd = add_months(maturity, -k * step, eom)
        if nd <= issue:
            first_notional_start = nd
            break
        ends.append(nd)
        k += 1
    ends.reverse()
    periods = []
    for i, e in enumerate(ends):
        a_start = issue if i == 0 else ends[i - 1]
        n_start = first_notional_start if i == 0 else ends[i - 1]
        periods.append(Period(a_start, e, n_start, e, adjust(e, bdc, holidays)))
    return tuple(periods)
