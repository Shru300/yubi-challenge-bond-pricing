import unittest
from datetime import date
from bondengine.daycount import DayCount as D, year_fraction as yf, days_30_360_us
from bondengine.schedule import BusinessDayConvention as B, adjust, add_months, build_schedule


class DayCountTests(unittest.TestCase):
    def test_30_360_us_known(self):
        self.assertEqual(days_30_360_us(date(2021, 1, 31), date(2021, 3, 1)), 31)
        self.assertEqual(days_30_360_us(date(2021, 2, 28), date(2021, 3, 31)), 30)   # EOM Feb rule
        self.assertEqual(days_30_360_us(date(2021, 1, 1), date(2022, 1, 1)), 360)

    def test_30e_360(self):
        self.assertAlmostEqual(yf(D.THIRTY_E_360, date(2021, 1, 31), date(2021, 3, 31)), 60 / 360)

    def test_act_conventions(self):
        a, b = date(2021, 1, 1), date(2021, 4, 1)
        self.assertAlmostEqual(yf(D.ACT_360, a, b), 90 / 360)
        self.assertAlmostEqual(yf(D.ACT_365F, a, b), 90 / 365)

    def test_act_act_isda_spans_leap_year(self):
        v = yf(D.ACT_ACT_ISDA, date(2020, 7, 1), date(2021, 7, 1))
        self.assertAlmostEqual(v, 184 / 366 + 181 / 365, places=12)

    def test_icma(self):
        v = yf(D.ACT_ACT_ICMA, date(2021, 1, 1), date(2021, 4, 1), date(2021, 1, 1), date(2021, 7, 1), 2)
        self.assertAlmostEqual(v, 90 / (2 * 181))

    def test_additivity_30_360(self):
        a, m, b = date(2020, 3, 17), date(2021, 9, 30), date(2024, 2, 29)
        for dc in (D.THIRTY_E_360, D.ACT_360, D.ACT_365F, D.ACT_ACT_ISDA):
            self.assertAlmostEqual(yf(dc, a, m) + yf(dc, m, b), yf(dc, a, b), places=10)

    def test_reversed_dates_rejected(self):
        with self.assertRaises(ValueError):
            yf(D.ACT_360, date(2021, 2, 1), date(2021, 1, 1))


class ScheduleTests(unittest.TestCase):
    def test_regular_count(self):
        s = build_schedule(date(2020, 6, 30), date(2030, 6, 30), 2)
        self.assertEqual(len(s), 20)
        self.assertEqual(s[0].accrual_start, s[0].notional_start)

    def test_eom_rule(self):
        s = build_schedule(date(2020, 1, 1), date(2025, 2, 28), 2, eom=True, bdc=B.NONE)
        self.assertIn(date(2024, 8, 31), [p.accrual_end for p in s])
        s2 = build_schedule(date(2020, 1, 1), date(2025, 2, 28), 2, eom=False, bdc=B.NONE)
        self.assertIn(date(2024, 8, 28), [p.accrual_end for p in s2])

    def test_no_month_end_drift(self):
        import calendar
        s = build_schedule(date(2020, 1, 1), date(2030, 8, 31), 12, eom=True, bdc=B.NONE)
        for p in s:   # every date stays a true month end
            e = p.accrual_end
            self.assertEqual(e.day, calendar.monthrange(e.year, e.month)[1])

    def test_stub(self):
        s = build_schedule(date(2020, 2, 10), date(2022, 6, 30), 2, bdc=B.NONE)
        self.assertEqual(s[0].accrual_start, date(2020, 2, 10))
        self.assertEqual(s[0].notional_start, date(2019, 12, 30))
        self.assertEqual(s[0].accrual_end, date(2020, 6, 30))

    def test_contiguous_and_sorted(self):
        s = build_schedule(date(2019, 5, 5), date(2044, 11, 17), 4)
        for a, b in zip(s, s[1:]):
            self.assertEqual(a.accrual_end, b.accrual_start)
            self.assertLess(a.accrual_end, b.accrual_end)

    def test_business_day_conventions(self):
        sun = date(2024, 6, 30)
        self.assertEqual(adjust(sun, B.FOLLOWING), date(2024, 7, 1))
        self.assertEqual(adjust(sun, B.PRECEDING), date(2024, 6, 28))
        self.assertEqual(adjust(sun, B.MODIFIED_FOLLOWING), date(2024, 6, 28))   # would cross month
        self.assertEqual(adjust(sun, B.NONE), sun)
        self.assertEqual(adjust(date(2024, 7, 1), B.FOLLOWING, frozenset({date(2024, 7, 1)})), date(2024, 7, 2))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            build_schedule(date(2020, 1, 1), date(2019, 1, 1), 2)
        with self.assertRaises(ValueError):
            build_schedule(date(2020, 1, 1), date(2025, 1, 1), 5)


if __name__ == "__main__":
    unittest.main()
