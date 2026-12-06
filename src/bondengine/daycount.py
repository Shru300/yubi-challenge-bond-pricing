"""Day-count conventions. Pure functions, no global state."""
from __future__ import annotations

import calendar
from datetime import date
from enum import Enum
from typing import Optional


class DayCount(str, Enum):
    THIRTY_360_US = "30/360US"
    THIRTY_E_360 = "30E/360"
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    ACT_ACT_ISDA = "ACT/ACT ISDA"
    ACT_ACT_ICMA = "ACT/ACT ICMA"


def _last_dom(y: int, m: int) -> int:
    return calendar.monthrange(y, m)[1]


def _is_last_feb(d: date) -> bool:
    return d.month == 2 and d.day == _last_dom(d.year, 2)


def days_30_360_us(d1: date, d2: date) -> int:
    """US (NASD) bond basis, including end-of-February rules."""
    a, b = d1.day, d2.day
    if _is_last_feb(d1) and _is_last_feb(d2):
        b = 30
    if _is_last_feb(d1):
        a = 30
    if b == 31 and a >= 30:
        b = 30
    if a == 31:
        a = 30
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (b - a)


def days_30e_360(d1: date, d2: date) -> int:
    a, b = min(d1.day, 30), min(d2.day, 30)
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (b - a)


def _year_len(y: int) -> int:
    return 366 if calendar.isleap(y) else 365


def _act_act_isda(d1: date, d2: date) -> float:
    if d1.year == d2.year:
        return (d2 - d1).days / _year_len(d1.year)
    first = (date(d1.year + 1, 1, 1) - d1).days / _year_len(d1.year)
    last = (d2 - date(d2.year, 1, 1)).days / _year_len(d2.year)
    return first + last + (d2.year - d1.year - 1)


def year_fraction(
    dc: DayCount,
    d1: date,
    d2: date,
    p_start: Optional[date] = None,
    p_end: Optional[date] = None,
    freq: Optional[int] = None,
) -> float:
    """Year fraction between d1 <= d2. ICMA needs the notional period + frequency."""
    if d2 < d1:
        raise ValueError(f"d2 {d2} before d1 {d1}")
    if d1 == d2:
        return 0.0
    if dc is DayCount.THIRTY_360_US:
        return days_30_360_us(d1, d2) / 360.0
    if dc is DayCount.THIRTY_E_360:
        return days_30e_360(d1, d2) / 360.0
    if dc is DayCount.ACT_360:
        return (d2 - d1).days / 360.0
    if dc is DayCount.ACT_365F:
        return (d2 - d1).days / 365.0
    if dc is DayCount.ACT_ACT_ISDA:
        return _act_act_isda(d1, d2)
    if dc is DayCount.ACT_ACT_ICMA:
        if p_start is None or p_end is None or not freq:
            raise ValueError("ACT/ACT ICMA needs period start/end and frequency")
        return (d2 - d1).days / (freq * (p_end - p_start).days)
    raise ValueError(f"unsupported day count {dc}")
