"""Labelled synthetic panel: daily delivery orders for one restaurant brand in 30 Riyadh districts.

Every parameter is written down here (and in the README). Nothing comes from real users or a real brand.

log(orders[i,t]) = log(base_i) + trend_i * years(t)
                 + mix_i * weekly_res[dow] + (1 - mix_i) * weekly_off[dow]     Fri-Sat weekend vs office week
                 + mix_i * ramadan_res + (1 - mix_i) * ramadan_off             Ramadan shift (+ Eid dips)
                 + payday_i[t]                                                  27th-30th salary bump
                 + mix_i * summer_res                                           Jul-Aug travel dip
                 + macro[t] + north_i * north[t]                                shared AR(1) factors
                 + eps[i,t]   eps ~ AR(1), phi 0.5, sd 4%                       district noise
orders ~ Poisson(exp(log(orders)))
"""
from __future__ import annotations

import math
import random
from datetime import date, timedelta

from .panel import Panel

# (English, Arabic, residential mix 0..1, north factor loading 0..1). Real district names, invented numbers.
DISTRICTS = [
    ("Al Olaya", "العليا", 0.25, 0.45), ("Al Malqa", "الملقا", 0.80, 0.95), ("Al Yasmin", "الياسمين", 0.90, 0.95),
    ("Hittin", "حطين", 0.85, 0.90), ("Al Narjis", "النرجس", 0.92, 1.00), ("Al Sahafa", "الصحافة", 0.70, 0.90),
    ("Al Aqiq", "العقيق", 0.55, 0.85), ("King Fahd", "الملك فهد", 0.35, 0.60), ("Al Wurud", "الورود", 0.50, 0.55),
    ("Al Muruj", "المروج", 0.60, 0.70), ("Al Sulimaniyah", "السليمانية", 0.40, 0.45),
    ("Al Rawdah", "الروضة", 0.85, 0.35), ("Al Nakheel", "النخيل", 0.75, 0.65), ("Al Rabwah", "الربوة", 0.80, 0.25),
    ("Al Malaz", "الملز", 0.60, 0.30), ("Al Naseem", "النسيم", 0.90, 0.20), ("Al Hamra", "الحمراء", 0.80, 0.40),
    ("Qurtubah", "قرطبة", 0.88, 0.45), ("Al Qirawan", "القيروان", 0.92, 1.00), ("Al Arid", "العارض", 0.95, 1.00),
    ("Ishbiliyah", "إشبيلية", 0.90, 0.40), ("Al Munsiyah", "المونسية", 0.93, 0.50), ("Al Shifa", "الشفاء", 0.90, 0.05),
    ("Al Aziziyah", "العزيزية", 0.85, 0.00), ("Al Suwaidi", "السويدي", 0.88, 0.10),
    ("Dhahrat Laban", "ظهرة لبن", 0.90, 0.30), ("Al Nada", "الندى", 0.85, 0.85), ("Al Falah", "الفلاح", 0.75, 0.75),
    ("Al Ghadir", "الغدير", 0.70, 0.80), ("Al Izdihar", "الازدهار", 0.72, 0.60),
]

START = date(2024, 7, 1)
DAYS = 730  # 2024-07-01 .. 2026-06-30
# Calendar facts (Umm al-Qura, rounded to the day).
RAMADAN = [(date(2025, 3, 1), date(2025, 3, 29)), (date(2026, 2, 18), date(2026, 3, 19))]
EID = [(date(2025, 3, 30), date(2025, 4, 1)), (date(2026, 3, 20), date(2026, 3, 22)),
       (date(2025, 6, 6), date(2025, 6, 9)), (date(2026, 5, 26), date(2026, 5, 29))]

PARAMS = {
    "base_median_orders": 420, "base_log_sd": 0.45, "trend_mean": 0.08, "trend_sd": 0.10,
    # Mon..Sun log multipliers. Saudi weekend is Fri-Sat; Thursday night is the start of it.
    "weekly_res": [0.00, 0.00, 0.00, 0.06, 0.20, 0.17, 0.02],
    "weekly_off": [0.08, 0.08, 0.06, 0.03, -0.18, -0.12, 0.08],
    "ramadan_res": 0.12, "ramadan_off": -0.22, "eid": -0.25,
    "payday_days": {27: 0.07, 28: 0.06, 29: 0.04, 30: 0.03},
    "summer_res": -0.10, "macro_phi": 0.97, "macro_sd": 0.006, "north_phi": 0.95, "north_sd": 0.008,
    "noise_phi": 0.5, "noise_sd": 0.04,
}


def _in(d: date, ranges) -> bool:
    return any(a <= d <= b for a, b in ranges)


def _poisson(rng: random.Random, lam: float) -> int:
    if lam > 60:  # normal approximation is exact enough at these counts
        return max(0, round(rng.gauss(lam, math.sqrt(lam))))
    k, p, l = 0, 1.0, math.exp(-lam)
    while True:
        p *= rng.random()
        if p <= l:
            return k
        k += 1


def generate(seed: int = 7, days: int = DAYS) -> tuple[Panel, list[list[float]], dict]:
    """Return (orders panel, sales matrix, per-district parameters). Deterministic for a seed."""
    rng = random.Random(seed)
    P = PARAMS
    dates = [START + timedelta(days=t) for t in range(days)]
    macro, north = [0.0] * days, [0.0] * days
    for t in range(1, days):
        macro[t] = P["macro_phi"] * macro[t - 1] + rng.gauss(0, P["macro_sd"])
        north[t] = P["north_phi"] * north[t - 1] + rng.gauss(0, P["north_sd"])
    orders, sales, meta = [], [], {}
    for name, name_ar, mix, load in DISTRICTS:
        base = P["base_median_orders"] * math.exp(rng.gauss(0, P["base_log_sd"]))
        trend = rng.gauss(P["trend_mean"], P["trend_sd"])
        pay_scale = 0.6 + 0.8 * mix + rng.gauss(0, 0.1)
        aov = rng.uniform(48, 75)
        eps, row_o, row_s = 0.0, [], []
        for t, d in enumerate(dates):
            dow = d.weekday()
            lg = math.log(base) + trend * t / 365.25
            lg += mix * P["weekly_res"][dow] + (1 - mix) * P["weekly_off"][dow]
            if _in(d, RAMADAN):
                lg += mix * P["ramadan_res"] + (1 - mix) * P["ramadan_off"]
            if _in(d, EID):
                lg += P["eid"]
            lg += pay_scale * P["payday_days"].get(d.day, 0.0)
            if d.month in (7, 8):
                lg += mix * P["summer_res"]
            lg += macro[t] + load * north[t]
            eps = P["noise_phi"] * eps + rng.gauss(0, P["noise_sd"] * math.sqrt(1 - P["noise_phi"] ** 2))
            lg += eps
            o = _poisson(rng, math.exp(lg))
            row_o.append(float(o))
            row_s.append(round(o * aov * math.exp(rng.gauss(0, 0.02)), 2))
        orders.append(row_o)
        sales.append(row_s)
        meta[name] = {"base": round(base, 1), "trend": round(trend, 4), "mix": mix, "north": load, "aov": round(aov, 2)}
    panel = Panel("riyadh", "orders", "D", [d[0] for d in DISTRICTS], [d.isoformat() for d in dates], orders,
                  {d[0]: d[1] for d in DISTRICTS})
    return panel, sales, meta


def inject(values: list[list[float]], rows: list[int], start: int, length: int, lift: float) -> list[list[float]]:
    """Copy of values with a multiplicative lift on the given rows over [start, start+length)."""
    out = [list(r) for r in values]
    for i in rows:
        for t in range(start, start + length):
            out[i][t] = out[i][t] * (1 + lift)
    return out
