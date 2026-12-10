"""Placebo-calibrated inference.

Panel methods (DiD, SCM, ASCM): in-space placebo *groups*. Draw M random groups of controls the same size as the
treated group, pretend each was treated, refit it from the remaining controls, and record its error
t_j = log(1 + fake lift_j). Size-matched groups matter: an average of six districts is much smoother
than one district, so single-region placebos give intervals that are far too wide.

Naive pre/post: in-time placebos. Compare each earlier L-period block with the block before it, the way an analyst
would sanity-check a pre/post number.

With Settings.studentize the errors are divided by each fit's pre-period RMSE first (Abadie-style). In our Monte Carlo
that calibrated slightly worse than raw errors, so it is off by default and s = 1 below.

Interval for log(1 + lift):  [r - s * t_(hi), r - s * t_(lo)]   with conformal order statistics of the t_j.
p-value (two-sided):          (1 + #{|t_j| >= |r/s|}) / (M + 1).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .estimators import Fit, Settings, Window, fit_target
from .linalg import quantile_order
from .panel import Panel


@dataclass
class Null:
    """Placebo distribution of studentised errors for one method."""
    t: list[float]  # sorted

    def interval(self, r: float, s: float, alpha: float) -> tuple[float, float]:
        lo_q = quantile_order(self.t, alpha / 2)
        hi_q = quantile_order(self.t, 1 - alpha / 2)
        return math.exp(r - s * hi_q) - 1.0, math.exp(r - s * lo_q) - 1.0

    def p_value(self, r: float, s: float) -> float:
        z = abs(r / s)
        return (1 + sum(1 for t in self.t if abs(t) >= z - 1e-12)) / (len(self.t) + 1)

    def critical(self, alpha: float) -> float:
        """|t| above which p <= alpha."""
        a = sorted(abs(t) for t in self.t)
        m = len(a)
        # p <= alpha  <=>  #{|t_j| >= z} <= alpha (M+1) - 1
        k = math.floor(alpha * (m + 1)) - 1  # number of placebos allowed at or above z
        if k < 0:
            return math.inf
        return a[m - 1 - k] + 1e-12 if k < m else 0.0


def placebo_groups(rng: random.Random, controls: list[int], size: int, m: int) -> list[list[int]]:
    size = min(size, len(controls) - 3)  # keep at least 3 donors for every placebo fit
    seen, out = set(), []
    tries = 0
    while len(out) < m and tries < m * 20:
        tries += 1
        g = tuple(sorted(rng.sample(controls, size)))
        if g not in seen:
            seen.add(g)
            out.append(list(g))
    return out


def placebo_fits(win: Window, controls: list[int], size: int, m: int, rng: random.Random, st: Settings) -> list[Fit]:
    fits = []
    for grp in placebo_groups(rng, controls, size, m):
        rest = [j for j in controls if j not in grp]
        fits.append(fit_target(win, grp, rest, st))
    return fits


def panel_nulls(fits: list[Fit], methods=("did", "scm", "ascm")) -> dict[str, Null]:
    return {k: Null(sorted(f.log_ratio(k) / f.s[k] for f in fits)) for k in methods}


def naive_null(panel: Panel, rows: list[int], start: int, length: int, max_blocks: int = 52,
               values: list[list[float]] | None = None) -> Null:
    V = values if values is not None else panel.values
    agg = [sum(V[i][t] for i in rows) for t in range(start)]
    t = []
    end = start
    while end - 2 * length >= 0 and len(t) < max_blocks:
        b = sum(agg[end - length:end])
        a = sum(agg[end - 2 * length:end - length])
        t.append(math.log(b / a))
        end -= length
    if len(t) < 5:
        raise ValueError("not enough history for in-time placebos of the naive estimator")
    return Null(sorted(t))
