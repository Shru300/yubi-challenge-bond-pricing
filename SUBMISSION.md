# Problem 1 – High-Precision Bond Pricing Engine
**Candidate Name:** Shruti Rathi
**Institution & Roll Identifier:** VIT | 23BCG10099
**GitHub Repository Link:**https://github.com/Shru300/yubi-challenge-bond-pricing
**Target Commit Hash:** 1c7c6a25bb809fe63f423721343013fdc7ff342d
**Target Commit Hash:** 3fd3352275886793e0eff2cca1abd2cc9bfb074f


## 1. Problem Definition
Price fixed-coupon bonds deterministically and fast from heterogeneous term sheets (day counts, frequencies, EOM, stubs, business-day rules) and market quotes (yield, clean price, spread to a curve); output clean/dirty/accrued and risk; quantify price elasticity of demand.

## 2. Solution Approach with Use Case
1. Trader/ops submits a JSON batch of bonds + quotes.
2. Each term sheet becomes an immutable `Bond`; schedule and cash flows are computed once.
3. Quote is normalised to a yield (Newton–bisection for price quotes, curve interpolation for spreads).
4. Engine returns clean, dirty, accrued, modified duration, DV01, convexity; invalid records return an error row.
5. RFQ history feeds a demand-elasticity estimate with a confidence interval.

Trade-offs: float64 maths with Decimal only for output rounding (parity with a 50-digit reference verified to 1e-9). Stdlib-only for guaranteed reproducible builds. Errors isolated per record rather than failing a batch.

## 3. User Interface Design
CLI (`price`, `demo`, `bench`); JSON in/out with canonical ordering and a SHA-256 digest of results.

## 4. System Architecture & Technical Approach
Dirty price at settlement: P = Σ CFₖ·(1+y/f)^−(w+k), w = 1 − accrued fraction of current period; final period uses simple interest (street convention). Clean = P − accrued. Yield solves P(y) = target; P is strictly decreasing, so a bracketed Newton with bisection fallback always converges. Analytic dP/dy gives modified duration = −P′/P and DV01; convexity uses a central difference of P′. Schedules are generated backward from maturity anchored on the maturity date (no month-end drift); regular 30/360 and ICMA periods pay exactly c/f, ACT-based and stub periods pay c·yearfrac. Cash flows, period ends and fractions are tuples built once; settlement lookup is `bisect` O(log n). Elasticity: ln Q = a + ε ln P, OLS with t-based 95% CI; also ε(P,y) = −ModDur·y.

## 5. Invariants, Concurrency & Edge Conditions
Invariants (tested): par bond prices at 100; clean + accrued = dirty; yield→price→yield round-trip error < 1e-10 across all six day counts × four frequencies (observed 2.8e-14 on sample); price strictly decreasing in yield; numerical parity with a 50-digit Decimal reference < 1e-9; analytic duration/convexity match finite differences; identical bit-for-bit output serial vs. multi-process; ordered output.
Edge cases: settlement on coupon date (zero accrual), settlement at issue/maturity, EOM (Feb 28/29, 31st), short stub, leap years, negative yields, 500% yields, unattainable prices, zero coupon, last-period simple interest, malformed/garbage records, zero price variance in elasticity.
Concurrency: pure functions + immutable bonds; `ProcessPoolExecutor.map` preserves order.

## 6. Empirical Benchmarks & Performance Metrics
Env: Python 3.12.3, x86_64, **1 vCPU** sandbox; 1,000 seeded sample bonds (20,000 records for throughput). Latency per call: price-from-yield p50 3.8 µs / p99 8.6 µs (30-period bond); yield-from-price p50 25 µs / p99 49 µs; full record incl. schedule build p50 128 µs / p99 1.1 ms. about 1,700 records/s on 1 worker and about 7,700/s on 4 workers(including schedule generation). Multi-core scaling not measurable on 1 vCPU. Elasticity on synthetic RFQs (true ε = −2.2): estimate −2.24, CI95 (−2.50, −1.99). Baseline: sample data is synthetic and seeded (42); curve is illustrative.

## 7. Trade-Off Analysis & Scalability Limits
Float vs Decimal: speed vs exactness (mitigated by reference tests). Python vs compiled: readability and zero dependencies vs raw speed. At 10× scale the bottleneck is schedule generation (full record ≈128 µs vs 3.8 µs to reprice a built bond) and Python loops over long (monthly, 30y) bonds. Remediation: cache schedules keyed by term sheet, vectorise/port the pricing kernel to Rust or NumPy, shard by bond over workers, and stream results.
Not covered: calls/puts/OAS, floating or amortising bonds, ICMA long-stub splitting, holiday calendars beyond supplied sets.

## 8. AI Assistance Audit Log
Tool: Claude (Anthropic) for scaffolding, code and tests. Flaw 1: first draft bracketed yields at −90%·f, so an absurd price of 1e9 "solved" to a yield of about −170%; the unattainable-price edge test caught it; fixed by bounding at −50%. Flaw 2: naïve 30/360 period length gave 178/360 (not ½) for Aug 31→Feb 28, mis-stating coupons; fixed by treating regular 30/360 and ICMA periods as exactly 1/f. All AI output was reviewed and verified against independent tests.
