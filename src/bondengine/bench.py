"""Micro-benchmarks. Fixed seed; reports latency percentiles and throughput."""
from __future__ import annotations

import os
import platform
import time
from datetime import date
from typing import Dict, List

from .batch import price_all, price_record
from .bond import Bond
from .curve import Curve
from .daycount import DayCount
from .schedule import BusinessDayConvention


def _pct(xs: List[int], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] / 1000.0   # ns -> us


def run_bench(records: List[Dict], curve: Curve, workers: int) -> Dict:
    bond = Bond("BENCH", 0.0725, 2, date(2020, 3, 15), date(2040, 3, 15), DayCount.ACT_ACT_ICMA,
                BusinessDayConvention.MODIFIED_FOLLOWING)
    s = date(2026, 7, 10)
    lat_p, lat_y, lat_full = [], [], []
    clean = bond.clean_price(0.071, s)
    for _ in range(20000):
        t0 = time.perf_counter_ns(); bond.clean_price(0.071, s); lat_p.append(time.perf_counter_ns() - t0)
    for _ in range(5000):
        t0 = time.perf_counter_ns(); bond.yield_from_clean(clean, s); lat_y.append(time.perf_counter_ns() - t0)
    for r in records[:1000]:
        t0 = time.perf_counter_ns(); price_record(r, curve); lat_full.append(time.perf_counter_ns() - t0)
    big = (records * (20000 // max(1, len(records)) + 1))[:20000]
    t0 = time.perf_counter(); price_all(big, curve, 1); t1 = time.perf_counter() - t0
    t0 = time.perf_counter(); price_all(big, curve, workers); tn = time.perf_counter() - t0
    return {
        "env": f"Python {platform.python_version()} | {platform.machine()} | {os.cpu_count()} cpu",
        "price_from_yield_us": {"p50": _pct(lat_p, .5), "p95": _pct(lat_p, .95), "p99": _pct(lat_p, .99)},
        "yield_from_price_us": {"p50": _pct(lat_y, .5), "p95": _pct(lat_y, .95), "p99": _pct(lat_y, .99)},
        "full_record_us": {"p50": _pct(lat_full, .5), "p95": _pct(lat_full, .95), "p99": _pct(lat_full, .99)},
        "throughput_1_worker_per_s": len(big) / t1,
        f"throughput_{workers}_workers_per_s": len(big) / tn,
        "records": len(big),
    }
