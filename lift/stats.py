"""Uncertainty helpers for reporting the evaluation honestly."""
from __future__ import annotations

import math
import random


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def rmse(errs: list[float]) -> float:
    return math.sqrt(sum(e * e for e in errs) / len(errs)) if errs else float("nan")


def bootstrap_ratio(a: list[float], b: list[float], n_boot: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    """Paired bootstrap of rmse(a) / rmse(b) over simulation draws. Returns (point, lo95, hi95)."""
    rng = random.Random(seed)
    n = len(a)
    point = rmse(a) / rmse(b)
    vals = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        vals.append(rmse([a[i] for i in idx]) / rmse([b[i] for i in idx]))
    vals.sort()
    return point, vals[int(0.025 * n_boot)], vals[int(0.975 * n_boot) - 1]


def bootstrap_mean(x: list[float], n_boot: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    rng = random.Random(seed)
    n = len(x)
    vals = sorted(sum(x[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return sum(x) / n, vals[int(0.025 * n_boot)], vals[int(0.975 * n_boot) - 1]
