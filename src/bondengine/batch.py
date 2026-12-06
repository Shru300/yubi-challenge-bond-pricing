"""Batch pricing with deterministic output ordering and per-record error isolation."""
from __future__ import annotations

import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Dict, List, Sequence

from .bond import Bond
from .curve import Curve
from .daycount import DayCount
from .schedule import BusinessDayConvention

_Q6 = Decimal(1).scaleb(-6)
_Q10 = Decimal(1).scaleb(-10)


def _r(x: float, q: Decimal) -> float:
    return float(Decimal(repr(x)).quantize(q, rounding=ROUND_HALF_EVEN))


def price_record(rec: Dict, curve: Curve) -> Dict:
    try:
        bond = Bond(
            bond_id=rec["id"],
            coupon_rate=float(rec["coupon"]),
            frequency=int(rec["frequency"]),
            issue_date=date.fromisoformat(rec["issue"]),
            maturity_date=date.fromisoformat(rec["maturity"]),
            day_count=DayCount(rec.get("day_count", "30/360US")),
            bdc=BusinessDayConvention(rec.get("bdc", "MODIFIED_FOLLOWING")),
            eom=bool(rec.get("eom", False)),
            holidays=frozenset(date.fromisoformat(h) for h in rec.get("holidays", [])),
        )
        settle = date.fromisoformat(rec["settle"])
        qt, qv = rec["quote_type"], float(rec["quote_value"])
        if qt == "yield":
            y = qv
        elif qt == "spread_bps":
            y = curve.yield_at((bond.maturity_date - settle).days / 365.0) + qv / 1e4
        elif qt == "clean_price":
            y = bond.yield_from_clean(qv, settle)
        else:
            raise ValueError(f"unknown quote_type {qt!r}")
        a = bond.analytics(y, settle)
        return {"id": rec["id"], "yield": _r(y, _Q10), "clean": _r(a.clean, _Q6),
                "dirty": _r(a.dirty, _Q6), "accrued": _r(a.accrued, _Q6),
                "mod_duration": _r(a.modified_duration, _Q6), "dv01": _r(a.dv01, _Q10),
                "convexity": _r(a.convexity, _Q6)}
    except (ValueError, KeyError, TypeError, ArithmeticError, RuntimeError) as e:
        return {"id": rec.get("id"), "error": f"{type(e).__name__}: {e}"}


def _chunk(args):
    recs, t, y = args
    c = Curve(t, y)
    return [price_record(r, c) for r in recs]


def price_all(records: Sequence[Dict], curve: Curve, workers: int = 1, chunk: int = 250) -> List[Dict]:
    if workers <= 1 or len(records) <= chunk:
        return [price_record(r, curve) for r in records]
    jobs = [(list(records[i:i + chunk]), curve.t, curve.y) for i in range(0, len(records), chunk)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return [row for part in ex.map(_chunk, jobs) for row in part]   # map() preserves order


def digest(results: Sequence[Dict]) -> str:
    blob = json.dumps(results, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()
