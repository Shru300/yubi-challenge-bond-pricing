"""Seeded generator for data/. Run: PYTHONPATH=src python scripts/gen_sample_data.py"""
import json, random
from datetime import date, timedelta
from pathlib import Path

from bondengine.bond import Bond
from bondengine.daycount import DayCount
from bondengine.schedule import BusinessDayConvention

rng = random.Random(42)
out = Path(__file__).resolve().parents[1] / "data"
DCS = [d.value for d in DayCount]
BDCS = [b.value for b in BusinessDayConvention]
recs = []
for i in range(1000):
    issue = date(2015, 1, 1) + timedelta(days=rng.randint(0, 3650))
    maturity = issue + timedelta(days=rng.randint(2 * 365, 30 * 365))
    settle = issue + timedelta(days=rng.randint(0, (maturity - issue).days - 1))
    r = dict(id=f"BOND{i:04d}", coupon=rng.randint(0, 80) * 0.125 / 100, frequency=rng.choice([1, 2, 2, 4, 12]),
             issue=issue.isoformat(), maturity=maturity.isoformat(), settle=settle.isoformat(),
             day_count=rng.choice(DCS), bdc=rng.choice(BDCS), eom=rng.random() < 0.3)
    q = rng.choice(["yield", "clean_price", "spread_bps"])
    if q == "yield":
        r.update(quote_type="yield", quote_value=round(rng.uniform(0.01, 0.12), 6))
    elif q == "spread_bps":
        r.update(quote_type="spread_bps", quote_value=round(rng.uniform(-50, 400), 1))
    else:
        b = Bond(r["id"], r["coupon"], r["frequency"], issue, maturity, DayCount(r["day_count"]),
                 BusinessDayConvention(r["bdc"]), r["eom"])
        r.update(quote_type="clean_price", quote_value=round(b.clean_price(rng.uniform(0.01, 0.12), settle), 4))
    recs.append(r)
# deliberately invalid records: engine must isolate, not crash
recs[10]["settle"] = recs[10]["maturity"]
recs[20]["frequency"] = 5
recs[30]["quote_type"] = "magic"
(out / "sample_bonds.json").write_text(json.dumps(recs, separators=(",", ":")))
(out / "curve.json").write_text(json.dumps({"tenors": [.25, .5, 1, 2, 3, 5, 7, 10, 20, 30],
    "yields": [.0675, .068, .0685, .069, .0695, .0705, .0715, .072, .0735, .074]}))
import math
prices = [round(rng.uniform(95, 105), 3) for _ in range(200)]
qty = [round(5000 * (p / 100) ** -2.2 * math.exp(rng.gauss(0, 0.05)), 2) for p in prices]
(out / "rfq_history.json").write_text(json.dumps({"prices": prices, "quantities": qty}))
print("generated", len(recs), "bonds")
