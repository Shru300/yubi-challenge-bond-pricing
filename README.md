# Yubi Challenge – Problem 1: High-Precision Bond Pricing Engine

Deterministic, stdlib-only (zero dependencies) bond pricing engine: term-sheet conventions,
day-count fractions, cash-flow schedules, yield/price/accrued, risk (duration, DV01, convexity),
benchmark-curve spreads and price elasticity of demand.

## Run (one command, ~10 s)
```
make run          # docker build + run: tests, then end-to-end demo on data/sample_bonds.json
make local        # same without Docker (Python 3.12)
```
Price your own file: `PYTHONPATH=src python3 -m bondengine.cli price my_bonds.json --workers 4`

## Execution flow
```
term sheet ─► schedule.py (backward from maturity, EOM, stub, business-day adj.)
          ─► bond.py (immutable Bond: cash flows precomputed once)
quote (yield | clean price | spread over curve) ─► solver.py / curve.py ─► yield
yield + settlement ─► clean, dirty, accrued, mod. duration, DV01, convexity ─► batch.py (deterministic JSON + sha256)
RFQ history ─► elasticity.py (log-log OLS, CI95)
```
## Layout
`src/bondengine/` engine · `tests/` 44 unit / edge / invariant tests · `data/` seeded sample data
(`scripts/gen_sample_data.py` regenerates it) · `SUBMISSION.md` write-up.

## Input format (`data/sample_bonds.json`)
`id, coupon, frequency, issue, maturity, settle, day_count, bdc, eom, quote_type(yield|clean_price|spread_bps), quote_value`
Supported: 30/360US, 30E/360, ACT/360, ACT/365F, ACT/ACT ISDA, ACT/ACT ICMA; NONE/FOLLOWING/PRECEDING/MODIFIED_FOLLOWING;
frequencies 1,2,3,4,6,12; short-first-coupon stubs; EOM rule; holiday sets. Invalid records are
returned as `{"id", "error"}` and never abort the batch.
