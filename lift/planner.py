"""Pre-campaign planner: minimum detectable lift by number of regions x campaign length.

Idea: the past is a free A/A test. Slide a fake campaign across the history, fit the estimator exactly as the readout
would (same donors, same placebo calibration), and record how far off it is when nothing happened. Injecting a lift
of d only shifts the estimate by log(1 + d) (the counterfactual does not see post-period data), so the power at every
d comes from the same fits in closed form. MDE = smallest d detected in >= 80% of windows at alpha = 0.10.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .estimators import Settings, Window, fit_target, tune
from .inference import panel_nulls, placebo_fits
from .panel import Panel

GRID = [i / 400 for i in range(0, 161)]  # 0% .. 40% in 0.25% steps


@dataclass
class AAWindow:
    start: int
    r0: float  # A/A log error of the estimator
    s: float  # pre-period RMSE (studentiser)
    crit: float  # |t| needed for p <= alpha in this window


def aa_window(panel: Panel, start: int, length: int, fit_len: int, treated: list[int], m: int, rng: random.Random,
              st: Settings, alpha: float = 0.1, method: str = "ascm") -> AAWindow:
    win = Window(panel, start, length, fit_len)
    controls = [i for i in range(panel.n_units) if i not in treated]
    st = tune(win, controls, len(treated), rng, st)
    f = fit_target(win, treated, controls, st)
    null = panel_nulls(placebo_fits(win, controls, len(treated), m, rng, st), (method,))[method]
    return AAWindow(start, f.log_ratio(method), f.s[method], null.critical(alpha))


def power_at(windows: list[AAWindow], d: float) -> float:
    if not windows:
        return 0.0
    ld = math.log1p(d)
    return sum(1 for w in windows if abs(ld + w.r0) / w.s >= w.crit) / len(windows)


def power_curve(windows: list[AAWindow], grid=GRID) -> list[float]:
    out, best = [], 0.0
    for d in grid:
        best = max(best, power_at(windows, d))  # monotone envelope: larger lifts are never harder to detect
        out.append(best)
    return out


def mde_from_curve(curve: list[float], grid=GRID, target: float = 0.8) -> float | None:
    for d, p in zip(grid, curve):
        if p >= target and d > 0:
            return d
    return None


def history_starts(panel: Panel, length: int, fit_len: int, n: int, end: int | None = None,
                   step: int | None = None) -> list[int]:
    """The latest n fake-campaign starts whose whole window ends before `end` (default: end of data)."""
    end = panel.n_periods if end is None else end
    step = step or (7 if panel.freq == "D" else 2)
    starts, s = [], end - length
    while s >= fit_len and len(starts) < n:
        starts.append(s)
        s -= step
    return sorted(starts)


def plan_for_set(panel: Panel, treated: list[int], lengths: list[int], fit_len: int, n_windows: int = 16,
                 m: int = 49, seed: int = 0, st: Settings | None = None, end: int | None = None) -> dict:
    st = st or Settings()
    rng = random.Random(seed)
    out = {}
    for L in lengths:
        wins = [aa_window(panel, s, L, fit_len, treated, m, rng, st) for s in history_starts(panel, L, fit_len,
                                                                                               n_windows, end)]
        curve = power_curve(wins)
        out[L] = {"mde": mde_from_curve(curve), "curve": curve, "windows": len(wins),
                  "aa_errors": [math.expm1(w.r0) for w in wins]}
    return out


def mde_table(panel: Panel, sizes: list[int], lengths: list[int], fit_len: int, n_windows: int = 8, m: int = 40,
              seed: int = 0, st: Settings | None = None, pool: list[int] | None = None) -> dict:
    """MDE for 'any n regions' drawn from the pool: every placebo group doubles as a candidate treated group."""
    st = st or Settings()
    rng = random.Random(seed)
    pool = pool if pool is not None else list(range(panel.n_units))
    table = {}
    for n in sizes:
        for L in lengths:
            wins: list[AAWindow] = []
            for s in history_starts(panel, L, fit_len, n_windows):
                win = Window(panel, s, L, fit_len)
                st_w = tune(win, list(range(panel.n_units)), n, rng, st)
                fits = []
                for _ in range(m):
                    grp = rng.sample(pool, n)
                    rest = [j for j in range(panel.n_units) if j not in grp]
                    fits.append(fit_target(win, grp, rest, st_w))
                null = panel_nulls(fits, ("ascm",))["ascm"]
                crit = null.critical(0.1)
                wins.extend(AAWindow(s, f.log_ratio("ascm"), f.s["ascm"], crit) for f in fits)
            curve = power_curve(wins)
            table[(n, L)] = mde_from_curve(curve)
    return table
