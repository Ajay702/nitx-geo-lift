"""Counterfactual estimators: naive pre/post, two-way DiD, synthetic control, ridge-augmented synthetic control.

Everything works on *normalised* series: each region is divided by its own pre-period mean, so a group of six large
districts and a single small donor live on the same scale (1.0 = usual level). A group of regions is itself a
pre-mean-weighted average of normalised regions, so one Gram matrix per window serves every treated set and every
placebo set. That is what makes hundreds of placebo refits per campaign affordable in pure Python.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .linalg import Mat, Vec, simplex_qp, solve
from .panel import Panel

METHODS = ("naive", "did", "scm", "ascm")
METHOD_LABELS = {
    "naive": "Naive pre/post",
    "did": "Difference-in-differences",
    "scm": "Synthetic control",
    "ascm": "Augmented synthetic control",
}


class Window:
    """Sufficient statistics of one campaign window: [start - fit_len, start) is the pre-period, [start, start+L) post."""

    def __init__(self, panel: Panel, start: int, length: int, fit_len: int, values: list[list[float]] | None = None):
        if start - fit_len < 0 or start + length > panel.n_periods:
            raise ValueError(
                f"window does not fit: needs {fit_len} pre-periods before and {length} periods from index {start} "
                f"(panel has {panel.n_periods})")
        V = values if values is not None else panel.values
        self.panel, self.start, self.L, self.T = panel, start, length, fit_len
        self.V = V
        N = panel.n_units
        pre = range(start - fit_len, start)
        post = range(start, start + length)
        self.m = [sum(V[i][t] for t in pre) / fit_len for i in range(N)]
        if any(m <= 0 for m in self.m):
            raise ValueError("a region has zero KPI over the pre-period")
        X = [[V[i][t] / self.m[i] - 1.0 for t in pre] for i in range(N)]
        self.X = X
        G = [[0.0] * N for _ in range(N)]
        for i in range(N):
            xi = X[i]
            for j in range(i, N):
                G[i][j] = G[j][i] = sum(a * b for a, b in zip(xi, X[j]))
        self.G: Mat = G
        self.S: Vec = [sum(V[i][t] for t in post) / self.m[i] for i in range(N)]  # post sums, normalised
        last = range(start - min(length, fit_len), start)
        # Contiguous pre-period folds for blocked cross-validation of the weight penalty.
        self.folds: list[Mat] = []
        n_folds = 3
        edges = [round(k * fit_len / n_folds) for k in range(n_folds + 1)]
        for k in range(n_folds):
            a0, a1 = edges[k], edges[k + 1]
            Gk = [[0.0] * N for _ in range(N)]
            for i in range(N):
                xi = X[i][a0:a1]
                for j in range(i, N):
                    Gk[i][j] = Gk[j][i] = sum(p * q for p, q in zip(xi, X[j][a0:a1]))
            self.folds.append(Gk)
        self.P: Vec = [sum(V[i][t] for t in last) / self.m[i] * length / len(last) for i in range(N)]

    def agg(self, rows: list[int]) -> dict[int, float]:
        tot = sum(self.m[i] for i in rows)
        return {i: self.m[i] / tot for i in rows}

    def level(self, rows: list[int]) -> float:
        """Raw KPI per period of the group in the pre-period (to turn normalised effects back into orders)."""
        return sum(self.m[i] for i in rows)


@dataclass
class Fit:
    """One target (treated or placebo group) fitted against a donor pool."""
    y: float  # normalised post sum of the target (untreated part)
    cf: dict[str, float]  # normalised post-sum counterfactual per method
    s: dict[str, float]  # pre-period RMSE per method (normalised units), used to studentise
    donors: list[int] = field(default_factory=list)
    w_scm: Vec = field(default_factory=list)
    gamma_ascm: Vec = field(default_factory=list)  # ASCM = weighting estimator with weights w + ridge correction
    pre_rmse: dict[str, float] = field(default_factory=dict)  # pre-period fit error per method (always reported)

    def log_ratio(self, method: str, lift: float = 0.0) -> float:
        """log((1+lift) * y / cf): the estimate of log(1+lift) when the true lift is `lift`."""
        return math.log((1.0 + lift) * self.y / self.cf[method])


@dataclass
class Settings:
    max_donors: int = 30  # donor screening: keep the K controls most correlated with the target in the pre-period
    ridge: float = 1.0  # ridge penalty as a multiple of the mean diagonal of the donor Gram matrix
    zeta: float = 0.0  # weight penalty zeta*||w||^2 (multiple of mean donor Gram diagonal); 0 = plain SCM
    zeta_grid: tuple = (0.0, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0)
    studentize: bool = False  # divide placebo errors by pre-period RMSE (tested: worse calibrated)
    tune: bool = True  # choose zeta per window by blocked CV on control groups
    qp_iters: int = 600


def fit_target(win: Window, target: list[int], controls: list[int], st: Settings) -> Fit:
    a = win.agg(target)
    G = win.G
    N = len(G)
    # g = G a  (inner products of every region with the target), c = a' G a
    g = [0.0] * N
    for i, ai in a.items():
        Gi = G[i]
        for j in range(N):
            g[j] += ai * Gi[j]
    c = sum(ai * g[i] for i, ai in a.items())
    y = sum(ai * win.S[i] for i, ai in a.items())
    L, T = win.L, win.T

    cf, s = {}, {}
    # Naive: the target's own previous L periods.
    cf["naive"] = sum(ai * win.P[i] for i, ai in a.items())
    s["naive"] = 1.0

    # DiD on normalised levels: equal-weighted controls.
    n = len(controls)
    w_eq = 1.0 / n
    bsum = sum(g[j] for j in controls)
    Gsum = sum(G[i][j] for i in controls for j in controls)
    cf["did"] = L + w_eq * sum(win.S[j] - L for j in controls)
    s["did"] = math.sqrt(max(c - 2 * w_eq * bsum + w_eq * w_eq * Gsum, 1e-18) / T)

    # Donor screening by pre-period correlation.
    corr = sorted(controls, key=lambda j: -g[j] / math.sqrt(max(G[j][j] * c, 1e-18)))
    D = corr[: st.max_donors]
    GD = [[G[i][j] for j in D] for i in D]
    bD = [g[j] for j in D]
    z = st.zeta * sum(GD[k][k] for k in range(len(D))) / len(D)
    w = simplex_qp([[GD[r][k] + (z if r == k else 0.0) for k in range(len(D))] for r in range(len(D))], bD,
                   iters=st.qp_iters)
    Gw = [sum(GD[r][k] * w[k] for k in range(len(D))) for r in range(len(D))]
    mse = (c - 2 * sum(bi * wi for bi, wi in zip(bD, w)) + sum(wi * gwi for wi, gwi in zip(w, Gw))) / T
    SD = [win.S[j] - L for j in D]
    cf["scm"] = L + sum(wi * si for wi, si in zip(w, SD))
    s["scm"] = math.sqrt(max(mse, 1e-18))

    # Ridge augmentation (Ben-Michael, Feller & Rothstein 2021): correct the SCM counterfactual by a ridge regression
    # of post outcomes on pre outcomes among donors, applied to the leftover pre-period imbalance r = x1 - X0'w.
    # In dual form the correction is (b - G w)' (G + lam I)^-1 S_post, i.e. extra donor weights alpha.
    lam = st.ridge * sum(GD[k][k] for k in range(len(D))) / len(D)
    resid = [bi - gwi for bi, gwi in zip(bD, Gw)]
    A = [[GD[r][k] + (lam if r == k else 0.0) for k in range(len(D))] for r in range(len(D))]
    alpha = solve(A, resid)
    cf["ascm"] = cf["scm"] + sum(ai * si for ai, si in zip(alpha, SD))
    s["ascm"] = s["scm"]
    pre = dict(s)
    if not st.studentize:
        s = {k: 1.0 for k in s}
    return Fit(y=y, cf=cf, s=s, donors=D, w_scm=w, gamma_ascm=[wi + ai for wi, ai in zip(w, alpha)], pre_rmse=pre)


def _screen(G: Mat, g: Vec, c: float, controls: list[int], k: int) -> list[int]:
    return sorted(controls, key=lambda j: -g[j] / math.sqrt(max(G[j][j] * c, 1e-18)))[:k]


def cv_error(win: Window, target: list[int], controls: list[int], st: Settings, zetas) -> list[float]:
    """Blocked cross-validation error of the penalised SCM fit for each zeta (held-out pre-period folds)."""
    a = win.agg(target)
    N = len(win.G)
    def gvec(M):
        g = [0.0] * N
        for i, ai in a.items():
            Mi = M[i]
            for j in range(N):
                g[j] += ai * Mi[j]
        return g
    g = gvec(win.G)
    c = sum(ai * g[i] for i, ai in a.items())
    D = _screen(win.G, g, c, controls, st.max_donors)
    errs = [0.0] * len(zetas)
    for Gk in win.folds:
        gk = gvec(Gk)
        ck = sum(ai * gk[i] for i, ai in a.items())
        Gtr = [[win.G[i][j] - Gk[i][j] for j in D] for i in D]
        btr = [g[j] - gk[j] for j in D]
        md = sum(Gtr[r][r] for r in range(len(D))) / len(D)
        GkD = [[Gk[i][j] for j in D] for i in D]
        bk = [gk[j] for j in D]
        for zi, zeta in enumerate(zetas):
            z = zeta * md
            w = simplex_qp([[Gtr[r][q] + (z if r == q else 0.0) for q in range(len(D))] for r in range(len(D))],
                           btr, iters=st.qp_iters)
            Gw = [sum(GkD[r][q] * w[q] for q in range(len(D))) for r in range(len(D))]
            errs[zi] += ck - 2 * sum(b * x for b, x in zip(bk, w)) + sum(x * y for x, y in zip(w, Gw))
    return errs


def tune(win: Window, controls: list[int], size: int, rng, st: Settings, groups: int = 8) -> Settings:
    """Pick the weight penalty once per window by blocked CV on random control groups of the campaign's size.

    Noisy panels (little shared structure) push zeta up, towards equal weights (DiD-like); structured panels keep
    zeta near 0 (classic SCM). The treated group's post-period is never looked at.
    """
    from dataclasses import replace

    if not st.tune:
        return st
    tot = [0.0] * len(st.zeta_grid)
    size = min(size, len(controls) - 3)
    for _ in range(groups):
        grp = rng.sample(controls, size)
        rest = [j for j in controls if j not in grp]
        for i, e in enumerate(cv_error(win, grp, rest, st, st.zeta_grid)):
            tot[i] += e
    best = min(range(len(tot)), key=lambda i: tot[i])
    return replace(st, zeta=st.zeta_grid[best])


def counterfactual_series(win: Window, target: list[int], fit: Fit, method: str, t0: int, t1: int) -> list[float]:
    """Raw-unit counterfactual of the target for periods [t0, t1) using the window's normalisation."""
    V = win.V
    level = win.level(target)
    if method in ("scm", "ascm"):
        weights = fit.w_scm if method == "scm" else fit.gamma_ascm
        out = []
        for t in range(t0, t1):
            x = sum(wk * (V[j][t] / win.m[j] - 1.0) for wk, j in zip(weights, fit.donors))
            out.append(level * (1.0 + x))
        return out
    if method == "naive":
        return [level * fit.cf["naive"] / win.L] * (t1 - t0)
    raise ValueError(method)
