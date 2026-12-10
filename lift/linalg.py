"""Small dense linear algebra in pure Python (the donor pools are <= ~40 regions, so this is fast enough)."""
from __future__ import annotations

import math

Vec = list[float]
Mat = list[list[float]]


def gram(rows: Mat) -> Mat:
    """G[i][j] = <rows[i], rows[j]>."""
    n = len(rows)
    G = [[0.0] * n for _ in range(n)]
    for i in range(n):
        ri = rows[i]
        for j in range(i, n):
            s = sum(a * b for a, b in zip(ri, rows[j]))
            G[i][j] = G[j][i] = s
    return G


def matvec(A: Mat, x: Vec) -> Vec:
    return [sum(a * b for a, b in zip(row, x)) for row in A]


def dot(a: Vec, b: Vec) -> float:
    return sum(x * y for x, y in zip(a, b))


def project_simplex(v: Vec) -> Vec:
    """Euclidean projection onto {w >= 0, sum w = 1} (Held et al. / Duchi et al. sort method)."""
    u = sorted(v, reverse=True)
    css, theta = 0.0, 0.0
    for k, uk in enumerate(u, 1):
        css += uk
        t = (css - 1.0) / k
        if uk - t > 0:
            theta = t
    return [max(x - theta, 0.0) for x in v]


def max_eigen(G: Mat, iters: int = 30) -> float:
    n = len(G)
    x = [1.0 / math.sqrt(n)] * n
    lam = 0.0
    for _ in range(iters):
        y = matvec(G, x)
        norm = math.sqrt(dot(y, y))
        if norm == 0:
            return 0.0
        x = [v / norm for v in y]
        lam = norm
    return lam


def simplex_qp(G: Mat, b: Vec, iters: int = 600, tol: float = 1e-9) -> Vec:
    """argmin_w w'Gw - 2 b'w  subject to w on the simplex. Accelerated projected gradient (FISTA).

    This is the synthetic-control weight problem written in Gram form: G = X0 X0', b = X0 x1, where X0 holds the
    donors' pre-period series and x1 the treated series.
    """
    n = len(b)
    if n == 1:
        return [1.0]
    L = 2.0 * max_eigen(G) * 1.01 + 1e-12
    w = [1.0 / n] * n
    y, tk = w[:], 1.0
    for _ in range(iters):
        g = matvec(G, y)
        w_new = project_simplex([yi - 2.0 * (gi - bi) / L for yi, gi, bi in zip(y, g, b)])
        t_new = (1 + math.sqrt(1 + 4 * tk * tk)) / 2
        mom = (tk - 1) / t_new
        delta = max(abs(a - c) for a, c in zip(w_new, w))
        y = [a + mom * (a - c) for a, c in zip(w_new, w)]
        w, tk = w_new, t_new
        if delta < tol:
            break
    return w


def solve(A: Mat, b: Vec) -> Vec:
    """Solve A x = b by Gaussian elimination with partial pivoting."""
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-14:
            raise ValueError("singular system")
        M[c], M[p] = M[p], M[c]
        piv = M[c][c]
        for r in range(c + 1, n):
            f = M[r][c] / piv
            if f:
                Mr, Mc = M[r], M[c]
                for k in range(c, n + 1):
                    Mr[k] -= f * Mc[k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))) / M[r][r]
    return x


def quantile_order(sorted_vals: Vec, q: float) -> float:
    """Conformal-style order statistic: the ceil((m+1) q)-th smallest of m values (clamped)."""
    m = len(sorted_vals)
    k = math.ceil((m + 1) * q)
    k = min(max(k, 1), m)
    return sorted_vals[k - 1]
