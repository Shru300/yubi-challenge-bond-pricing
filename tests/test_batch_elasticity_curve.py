import json
import math
import random
import unittest
from pathlib import Path

from bondengine.batch import digest, price_all, price_record
from bondengine.curve import Curve
from bondengine.elasticity import (demand_at_price, fit_demand_elasticity, price_yield_elasticity)

DATA = Path(__file__).resolve().parents[1] / "data"
RECS = json.loads((DATA / "sample_bonds.json").read_text())
CURVE = Curve(**{"tenors": [1, 5, 10], "yields": [0.05, 0.06, 0.07]})


class BatchTests(unittest.TestCase):
    def test_parallel_equals_serial_bit_for_bit(self):
        a = price_all(RECS[:600], CURVE, 1)
        b = price_all(RECS[:600], CURVE, 3, chunk=100)
        self.assertEqual(digest(a), digest(b))

    def test_order_preserved(self):
        res = price_all(RECS[:300], CURVE, 2, chunk=50)
        self.assertEqual([r["id"] for r in res], [r["id"] for r in RECS[:300]])

    def test_bad_records_isolated(self):
        res = price_all(RECS, CURVE, 1)
        errs = {r["id"] for r in res if "error" in r}
        self.assertEqual(errs, {RECS[10]["id"], RECS[20]["id"], RECS[30]["id"]})
        self.assertEqual(len(res), len(RECS))

    def test_garbage_record_does_not_raise(self):
        self.assertIn("error", price_record({"id": "x"}, CURVE))
        self.assertIn("error", price_record({}, CURVE))

    def test_quote_type_parity(self):
        r = dict(RECS[0]); r.update(quote_type="yield", quote_value=0.07)
        y = price_record(r, CURVE)
        r2 = dict(r); r2.update(quote_type="clean_price", quote_value=y["clean"])
        self.assertAlmostEqual(price_record(r2, CURVE)["yield"], 0.07, places=6)


class CurveTests(unittest.TestCase):
    def test_interp_and_extrapolation(self):
        self.assertAlmostEqual(CURVE.yield_at(3), 0.055)
        self.assertEqual(CURVE.yield_at(0.1), 0.05)
        self.assertEqual(CURVE.yield_at(50), 0.07)

    def test_validation(self):
        with self.assertRaises(ValueError):
            Curve([1, 1], [0.1, 0.2])
        with self.assertRaises(ValueError):
            Curve([], [])


class ElasticityTests(unittest.TestCase):
    def test_exact_recovery_noiseless(self):
        ps = [90 + i for i in range(20)]
        f = fit_demand_elasticity(ps, [1000 * p ** -1.5 for p in ps])
        self.assertAlmostEqual(f.epsilon, -1.5, places=10)
        self.assertAlmostEqual(f.r2, 1.0, places=10)

    def test_noisy_recovery_inside_ci(self):
        rng = random.Random(5)
        ps = [rng.uniform(95, 105) for _ in range(200)]
        qs = [5000 * (p / 100) ** -2.2 * math.exp(rng.gauss(0, 0.05)) for p in ps]
        f = fit_demand_elasticity(ps, qs)
        self.assertTrue(f.ci95[0] <= -2.2 <= f.ci95[1])
        self.assertIn("elastic", f.regime)

    def test_degenerate_inputs(self):
        with self.assertRaises(ValueError):
            fit_demand_elasticity([100, 100, 100], [1, 2, 3])
        with self.assertRaises(ValueError):
            fit_demand_elasticity([1, 2], [1, 2])
        with self.assertRaises(ValueError):
            fit_demand_elasticity([1, 2, -3], [1, 2, 3])

    def test_demand_projection_and_yield_elasticity(self):
        self.assertAlmostEqual(demand_at_price(-2.0, 100, 1000, 110), 1000 / 1.21)
        self.assertAlmostEqual(price_yield_elasticity(7.0, 0.05), -0.35)


if __name__ == "__main__":
    unittest.main()
