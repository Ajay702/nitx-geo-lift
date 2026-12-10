import math
import random
import unittest

from lift.estimators import Settings, Window, fit_target, tune
from lift.inference import Null, naive_null, panel_nulls, placebo_fits
from lift.linalg import project_simplex, simplex_qp, solve
from lift.panel import Panel
from lift.planner import AAWindow, mde_from_curve, power_curve
from lift.stats import wilson
from lift.synth import generate, inject


def factor_panel(n=16, t=200, noise=0.0, seed=1):
    """Each region = scale * (1 + loading . factors) (+ noise). Treated groups are spanned by donors."""
    rng = random.Random(seed)
    f1 = [math.sin(2 * math.pi * k / 7) for k in range(t)]
    f2 = [k / t for k in range(t)]
    vals = []
    for i in range(n):
        a, b, s = rng.uniform(0.05, 0.2), rng.uniform(-0.3, 0.3), rng.uniform(100, 1000)
        vals.append([s * (1 + a * f1[k] + b * f2[k]) * (1 + rng.gauss(0, noise)) for k in range(t)])
    return Panel("test", "orders", "D", [f"R{i}" for i in range(n)], [f"d{k}" for k in range(t)], vals)


class LinalgTest(unittest.TestCase):
    def test_projection_on_simplex(self):
        for v in ([0.3, 0.2, 0.9], [-1.0, 2.0, 0.1, 0.1], [5.0, 5.0]):
            w = project_simplex(v)
            self.assertAlmostEqual(sum(w), 1.0, places=12)
            self.assertTrue(all(x >= 0 for x in w))

    def test_qp_weights_on_simplex_and_exact_when_feasible(self):
        rng = random.Random(0)
        X = [[rng.gauss(0, 1) for _ in range(40)] for _ in range(6)]
        true = [0.5, 0.3, 0.2, 0, 0, 0]
        x1 = [sum(true[i] * X[i][t] for i in range(6)) for t in range(40)]
        G = [[sum(a * b for a, b in zip(X[i], X[j])) for j in range(6)] for i in range(6)]
        b = [sum(a * c for a, c in zip(X[i], x1)) for i in range(6)]
        w = simplex_qp(G, b, iters=5000, tol=1e-13)
        self.assertAlmostEqual(sum(w), 1.0, places=9)
        self.assertTrue(all(x >= -1e-12 for x in w))
        for a, c in zip(w, true):
            self.assertAlmostEqual(a, c, places=3)

    def test_solve(self):
        A = [[4.0, 1.0, 0.0], [1.0, 3.0, 1.0], [0.0, 1.0, 2.0]]
        x = solve(A, [1.0, 2.0, 3.0])
        for row, rhs in zip(A, [1.0, 2.0, 3.0]):
            self.assertAlmostEqual(sum(a * b for a, b in zip(row, x)), rhs, places=10)


class EstimatorTest(unittest.TestCase):
    def test_zero_lift_recovered_on_noiseless_data(self):
        p = factor_panel()
        win = Window(p, 150, 14, 120)
        treated = [0, 1, 2]
        f = fit_target(win, treated, list(range(3, 16)), Settings(tune=False))
        for m in ("scm", "ascm"):
            self.assertLess(abs(math.expm1(f.log_ratio(m))), 0.003, m)
        self.assertAlmostEqual(sum(f.w_scm), 1.0, places=9)
        self.assertTrue(all(w >= 0 for w in f.w_scm))

    def test_known_lift_recovered(self):
        p = factor_panel(noise=0.01)
        rows = [0, 1, 2, 3]
        lifted = inject(p.values, rows, 150, 21, 0.08)
        win = Window(p, 150, 21, 120, values=lifted)
        f = fit_target(win, rows, list(range(4, 16)), Settings(tune=False))
        self.assertAlmostEqual(math.expm1(f.log_ratio("ascm")), 0.08, delta=0.015)

    def test_naive_is_fooled_by_trend_but_scm_is_not(self):
        p = factor_panel()
        win = Window(p, 150, 14, 120)
        f = fit_target(win, [5, 6], [i for i in range(16) if i not in (5, 6)], Settings(tune=False))
        self.assertLess(abs(math.expm1(f.log_ratio("ascm"))), abs(math.expm1(f.log_ratio("naive"))) + 1e-9)

    def test_tuning_picks_from_grid(self):
        p = factor_panel(noise=0.05)
        win = Window(p, 150, 14, 120)
        st = tune(win, list(range(4, 16)), 4, random.Random(0), Settings())
        self.assertIn(st.zeta, Settings().zeta_grid)


class InferenceTest(unittest.TestCase):
    def test_interval_and_p_value(self):
        null = Null(sorted([-0.05 + 0.1 * k / 99 for k in range(100)]))  # uniform-ish errors in [-5%, 5%]
        lo, hi = null.interval(math.log(1.10), 1.0, 0.1)
        self.assertLess(lo, 0.10)
        self.assertGreater(hi, 0.10)
        self.assertLess(lo, 0.06)
        self.assertLess(null.p_value(math.log(1.2), 1.0), 0.02)
        self.assertGreater(null.p_value(0.0, 1.0), 0.5)

    def test_critical_matches_p_value(self):
        null = Null(sorted(random.Random(3).gauss(0, 1) for _ in range(99)))
        c = null.critical(0.1)
        self.assertLessEqual(null.p_value(c + 1e-9, 1.0), 0.1)
        self.assertGreater(null.p_value(c - 1e-3, 1.0), 0.1)

    def test_placebo_groups_exclude_treated_and_match_size(self):
        p = factor_panel(noise=0.03)
        win = Window(p, 150, 14, 120)
        controls = list(range(4, 16))
        fits = placebo_fits(win, controls, 4, 20, random.Random(0), Settings(tune=False))
        self.assertEqual(len(fits), 20)
        for f in fits:
            self.assertTrue(set(f.donors) <= set(controls))
        nulls = panel_nulls(fits)
        self.assertEqual(set(nulls), {"did", "scm", "ascm"})

    def test_naive_null_needs_history(self):
        p = factor_panel()
        self.assertGreaterEqual(len(naive_null(p, [0, 1], 150, 14).t), 5)
        with self.assertRaises(ValueError):
            naive_null(p, [0, 1], 40, 14)


class PlannerTest(unittest.TestCase):
    def test_power_monotone_and_mde(self):
        wins = [AAWindow(0, e, 1.0, 0.05) for e in (-0.02, -0.01, 0.0, 0.01, 0.02)]
        curve = power_curve(wins)
        self.assertEqual(curve, sorted(curve))
        mde = mde_from_curve(curve)
        self.assertIsNotNone(mde)
        self.assertTrue(0.05 <= mde <= 0.08)


class SynthAndStatsTest(unittest.TestCase):
    def test_synthetic_panel_is_deterministic_and_has_calendar_effects(self):
        a, _, _ = generate(seed=7)
        b, _, _ = generate(seed=7)
        self.assertEqual(a.values[0][:30], b.values[0][:30])
        self.assertEqual((a.n_units, a.n_periods), (30, 730))
        # Fri/Sat above Mon-Wed for a residential district (Al Narjis) on average.
        i = a.index("Al Narjis")
        from datetime import date
        wk = {d: [] for d in range(7)}
        for t, d in enumerate(a.periods):
            wk[date.fromisoformat(d).weekday()].append(a.values[i][t])
        mean = lambda xs: sum(xs) / len(xs)
        self.assertGreater(mean(wk[4]), 1.1 * mean(wk[1]))

    def test_wilson(self):
        lo, hi = wilson(50, 100)
        self.assertTrue(0.39 < lo < 0.41 and 0.59 < hi < 0.61)


if __name__ == "__main__":
    unittest.main()
