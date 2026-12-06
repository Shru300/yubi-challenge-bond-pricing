"""CLI:  python -m bondengine.cli {price|demo|bench}"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from .batch import digest, price_all
from .bench import run_bench
from .bond import Bond
from .curve import Curve
from .elasticity import fit_demand_elasticity, price_yield_elasticity

DATA = Path(__file__).resolve().parents[2] / "data"


def _load(path):
    return json.loads(Path(path).read_text())


def _curve(path):
    c = _load(path)
    return Curve(c["tenors"], c["yields"])


def cmd_price(a):
    res = price_all(_load(a.bonds), _curve(a.curve), a.workers)
    out = json.dumps(res, indent=1)
    Path(a.out).write_text(out) if a.out else print(out)
    print(f"sha256={digest(res)}", file=sys.stderr)


def cmd_demo(a):
    recs, curve = _load(DATA / "sample_bonds.json"), _curve(DATA / "curve.json")
    workers = min(4, os.cpu_count() or 1)
    print(f"== 1. Pricing {len(recs)} sample bonds ==")
    res = price_all(recs, curve, 1)
    ok = [r for r in res if "error" not in r]
    bad = [r for r in res if "error" in r]
    print(f"priced={len(ok)}  rejected(invalid input, isolated)={len(bad)}")
    for r in bad[:3]:
        print("  rejected:", r["id"], "->", r["error"])
    for r in ok[:3]:
        print("  ", r)
    print("\n== 2. Determinism ==")
    d1, d2 = digest(res), digest(price_all(recs, curve, workers))
    print(f"serial   sha256={d1[:16]}...\nparallel sha256={d2[:16]}...  identical={d1 == d2}")
    print("\n== 3. Round-trip invariant yield->price->yield ==")
    worst = 0.0
    for r in recs:
        if r.get("quote_type") != "yield":
            continue
        b = Bond(r["id"], r["coupon"], r["frequency"], date.fromisoformat(r["issue"]),
                 date.fromisoformat(r["maturity"]))
        try:
            s = date.fromisoformat(r["settle"])
            y = float(r["quote_value"])
            worst = max(worst, abs(b.yield_from_clean(b.clean_price(y, s), s) - y))
        except ValueError:
            pass
    print(f"max |y_solved - y_input| = {worst:.3e}")
    print("\n== 4. Price elasticity of demand (RFQ history) ==")
    h = _load(DATA / "rfq_history.json")
    fit = fit_demand_elasticity(h["prices"], h["quantities"])
    print(f"eps={fit.epsilon:.3f} se={fit.stderr:.3f} CI95=({fit.ci95[0]:.3f},{fit.ci95[1]:.3f}) "
          f"R2={fit.r2:.3f} -> {fit.regime}")
    b = Bond("DEMO", 0.07, 2, date(2020, 1, 15), date(2035, 1, 15))
    an = b.analytics(0.07, date(2026, 7, 10))
    print(f"yield-elasticity of price at y=7%: {price_yield_elasticity(an.modified_duration, 0.07):.3f}")
    print("\n== 5. Benchmarks ==")
    print(json.dumps(run_bench(recs, curve, workers), indent=1))


def cmd_bench(a):
    print(json.dumps(run_bench(_load(DATA / "sample_bonds.json"), _curve(DATA / "curve.json"), a.workers), indent=1))


def main(argv=None):
    p = argparse.ArgumentParser(prog="bondengine")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("price"); sp.add_argument("bonds"); sp.add_argument("--curve", default=str(DATA / "curve.json"))
    sp.add_argument("--out"); sp.add_argument("--workers", type=int, default=1); sp.set_defaults(fn=cmd_price)
    sub.add_parser("demo").set_defaults(fn=cmd_demo)
    sb = sub.add_parser("bench"); sb.add_argument("--workers", type=int, default=4); sb.set_defaults(fn=cmd_bench)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
