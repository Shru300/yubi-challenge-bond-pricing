import random
import unittest
from datetime import date
from decimal import Decimal, getcontext

from bondengine.bond import Bond
from bondengine.daycount import DayCount as D
from bondengine.schedule import BusinessDayConvention as B


def reference_dirty(bond: Bond, y: str, settle: date) -> Decimal:
    """Independent 50-digit Decimal implementation of the same street formula."""
    getcontext().prec = 50
    i, _, w = bond._state(settle)
    f = Decimal(bond.frequency)
    yd = Decimal(y)
    n = len(bond.cashflows) - i
    cfs = [Decimal(repr(c)) for c in bond.cashflows[i:]]
    cfs[-1] += Decimal(repr(bond.redemption))
    wd = Decimal(repr(w))
    if n == 1:
        return cfs[0] / (1 + wd * yd / f)
    return sum(c / (1 + yd / f) ** (wd + k) for k, c in enumerate(cfs))


def mk(c=0.06, f=2, issue=date(2020, 1, 15), mat=date(2035, 1, 15), dc=D.THIRTY_360_US, **kw):
    return Bond("T", c, f, issue, mat, dc, **kw)


class PricingInvariants(unittest.TestCase):
    def test_par_bond_prices_at_par(self):
        b = mk(0.05, 2, date(2020, 1, 15), date(2030, 1, 15))
        self.assertAlmostEqual(b.clean_price(0.05, date(2020, 1, 15)), 100.0, places=9)
        self.assertAlmostEqual(b.clean_price(0.05, date(2024, 7, 15)), 100.0, places=9)

    def test_zero_coupon_closed_form(self):
        b = mk(0.0, 2, date(2020, 1, 15), date(2030, 1, 15))
        self.assertAlmostEqual(b.clean_price(0.06, date(2020, 1, 15)), 100 / 1.03 ** 20, places=9)

    def test_accrued_mid_period(self):
        b = mk(0.06, 2, date(2020, 1, 15), date(2030, 1, 15), bdc=B.NONE)
        self.assertAlmostEqual(b.accrued_interest(date(2024, 4, 15)), 1.5, places=12)

    def test_settle_on_coupon_date_has_zero_accrual(self):
        b = mk(0.06, 2, date(2020, 1, 15), date(2030, 1, 15))
        self.assertEqual(b.accrued_interest(date(2024, 7, 15)), 0.0)
        self.assertAlmostEqual(b.dirty_price(0.06, date(2024, 7, 15)), b.clean_price(0.06, date(2024, 7, 15)))

    def test_clean_plus_accrued_is_dirty(self):
        b = mk(0.0725, 4, dc=D.ACT_ACT_ICMA)
        s = date(2026, 5, 3)
        self.assertAlmostEqual(b.clean_price(0.081, s) + b.accrued_interest(s), b.dirty_price(0.081, s), places=12)

    def test_zero_yield_equals_sum_of_cashflows(self):
        b = mk(0.06, 2, date(2020, 1, 15), date(2030, 1, 15))
        s = date(2022, 1, 15)
        i, _, _ = b._state(s)
        self.assertAlmostEqual(b.dirty_price(0.0, s), sum(b.cashflows[i:]) + 100.0, places=9)

    def test_monotone_decreasing_in_yield_property(self):
        rng = random.Random(1)
        b = mk(0.07, 2, dc=D.ACT_365F)
        s = date(2024, 3, 3)
        ys = sorted(rng.uniform(-0.02, 0.4) for _ in range(300))
        ps = [b.clean_price(y, s) for y in ys]
        self.assertTrue(all(p1 > p2 for p1, p2 in zip(ps, ps[1:])))

    def test_round_trip_property_all_conventions(self):
        rng = random.Random(7)
        for dc in D:
            for f in (1, 2, 4, 12):
                b = mk(rng.uniform(0, 0.12), f, date(2018, 3, 31), date(2041, 9, 30), dc, eom=True)
                for _ in range(40):
                    s = date.fromordinal(rng.randint(b.issue_date.toordinal(), b.maturity_date.toordinal() - 1))
                    y = rng.uniform(-0.01, 0.25)
                    self.assertAlmostEqual(b.yield_from_clean(b.clean_price(y, s), s), y, delta=1e-10)

    def test_numerical_parity_with_50_digit_reference(self):
        rng = random.Random(3)
        for dc in D:
            b = mk(0.0675, 2, date(2019, 2, 28), date(2039, 2, 28), dc, eom=True)
            for _ in range(60):
                s = date.fromordinal(rng.randint(b.issue_date.toordinal(), b.maturity_date.toordinal() - 1))
                y = round(rng.uniform(0.0, 0.15), 6)
                ref = reference_dirty(b, repr(y), s)
                self.assertLess(abs(Decimal(repr(b.dirty_price(y, s))) - ref), Decimal("1e-9"))

    def test_duration_dv01_convexity_vs_finite_difference(self):
        b = mk(0.07, 2, dc=D.ACT_ACT_ICMA)
        s, y, h = date(2026, 7, 10), 0.065, 1e-5
        a = b.analytics(y, s)
        pu, pd = b.dirty_price(y + h, s), b.dirty_price(y - h, s)
        self.assertAlmostEqual(a.modified_duration, -(pu - pd) / (2 * h) / a.dirty, places=6)
        self.assertAlmostEqual(a.convexity, (pu - 2 * a.dirty + pd) / h ** 2 / a.dirty, places=2)
        self.assertAlmostEqual(a.dv01, a.modified_duration * a.dirty * 1e-4, places=12)

    def test_convexity_positive_for_plain_bonds(self):
        self.assertGreater(mk().analytics(0.05, date(2025, 1, 1)).convexity, 0)

    def test_negative_yield_supported(self):
        b = mk(0.01)
        p = b.clean_price(-0.01, date(2024, 1, 1))
        self.assertAlmostEqual(b.yield_from_clean(p, date(2024, 1, 1)), -0.01, delta=1e-10)

    def test_final_period_simple_interest(self):
        b = mk(0.06, 2, date(2020, 1, 15), date(2030, 1, 15), bdc=B.NONE)
        s = date(2029, 10, 15)       # half of last period elapsed
        self.assertAlmostEqual(b.dirty_price(0.06, s), 103 / (1 + 0.5 * 0.03), places=9)

    def test_stub_first_coupon_prorated(self):
        b = Bond("S", 0.06, 2, date(2020, 3, 30), date(2022, 6, 30), D.THIRTY_360_US, B.NONE)
        self.assertAlmostEqual(b.cashflows[0], 100 * 0.06 * (90 / 360), places=12)   # Mar30 -> Jun30
        self.assertAlmostEqual(b.cashflows[1], 3.0, places=12)


class EdgeConditions(unittest.TestCase):
    def test_settlement_bounds(self):
        b = mk()
        with self.assertRaises(ValueError):
            b.clean_price(0.05, b.maturity_date)
        with self.assertRaises(ValueError):
            b.clean_price(0.05, date(2019, 12, 31))

    def test_unattainable_prices(self):
        b = mk()
        for bad in (0.0, -5.0, 1e9):
            with self.assertRaises(ValueError):
                b.yield_from_clean(bad, date(2024, 1, 1))

    def test_very_high_yield_converges(self):
        b = mk()
        s = date(2024, 1, 1)
        p = b.clean_price(5.0, s)
        self.assertAlmostEqual(b.yield_from_clean(p, s), 5.0, delta=1e-8)

    def test_deterministic_repeat(self):
        b = mk(0.0713, 4, dc=D.ACT_360)
        vals = {b.clean_price(0.0777, date(2025, 5, 5)) for _ in range(50)}
        self.assertEqual(len(vals), 1)

    def test_validation(self):
        with self.assertRaises(ValueError):
            mk(-0.01)
        with self.assertRaises(ValueError):
            mk(f=7)


if __name__ == "__main__":
    unittest.main()
