"""Monte Carlo benchmark with injected, known lifts.

Each draw: pick a random campaign window and a random treated group (4-8 regions), multiply the treated regions'
post-period KPI by (1 + lift) for lift in {0, 2, 5, 10}%, estimate with every method, and compare to the truth.
The four lift levels share one draw (common random numbers), which is valid because no estimator's counterfactual
looks at the treated post-period.

Pass criteria (from the brief):
  (a) false-positive rate at 0% lift <= 10% at alpha 0.10
  (b) 90% interval coverage within [85%, 95%]
  (c) ASCM lift-% RMSE at least 30% lower than DiD and naive pre/post
  (d) planner's predicted MDE gives 70-90% observed power when injected on held-out windows
"""
from __future__ import annotations

import json
import math
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from .estimators import METHOD_LABELS, METHODS, Settings, Window, fit_target, tune
from .inference import naive_null, panel_nulls, placebo_fits
from .panel import Panel, load_meridian
from .planner import aa_window, history_starts, mde_from_curve, power_curve
from .stats import bootstrap_mean, rmse, wilson
from .synth import DISTRICTS, EID, RAMADAN, generate

ROOT = Path(__file__).resolve().parent.parent
LIFTS = (0.0, 0.02, 0.05, 0.10)
ALPHA = 0.10


@dataclass(frozen=True)
class Spec:
    name: str
    label: str
    length: int
    fit_len: int
    sizes: tuple[int, int]
    split: int  # planner validation: plan before, test after
    unit: str
    design: str = "random"  # "random" groups, or "footprint": groups drawn where screens cluster (north Riyadh)


SPECS = {
    "riyadh": Spec("riyadh", "Synthetic Riyadh districts, daily orders (30 x 730 days)", 14, 168, (4, 8), 450, "days"),
    "riyadh_footprint": Spec("riyadh_footprint", "Synthetic Riyadh, treated groups drawn from the screen footprint "
                             "(north districts)", 14, 168, (4, 8), 450, "days", "footprint"),
    "meridian": Spec("meridian", "Google Meridian simulated geos, weekly conversions (40 x 156 weeks)", 4, 52, (4, 8),
                     104, "weeks"),
}

_PANELS: dict[str, Panel] = {}
SETTINGS = Settings()


def get_panel(name: str) -> Panel:
    if name not in _PANELS:
        if name in ("riyadh", "riyadh_footprint"):
            _PANELS[name] = generate(seed=7)[0]
        elif name == "meridian":
            _PANELS[name] = load_meridian(ROOT / "data" / "meridian" / "geo_all_channels.csv")
        else:
            raise KeyError(name)
    return _PANELS[name]


def draw_group(rng: random.Random, panel: Panel, k: int, design: str) -> list[int]:
    if design == "random":
        return sorted(rng.sample(range(panel.n_units), k))
    # Screen footprint: malls, restaurants and towers cluster in the north, so selection follows the north loading.
    weights = {i: 0.03 + DISTRICTS[i][3] ** 3 for i in range(panel.n_units)}
    out = []
    while len(out) < k:
        tot = sum(weights.values())
        x, acc = rng.random() * tot, 0.0
        for i, w in weights.items():
            acc += w
            if acc >= x:
                out.append(i)
                del weights[i]
                break
    return sorted(out)


def _touches_ramadan(panel: Panel, start: int, length: int, fit_len: int) -> bool:
    if not panel.name.startswith("riyadh"):
        return False
    from datetime import date

    ds = [date.fromisoformat(panel.periods[t]) for t in range(start - min(length, fit_len), start + length)]
    return any(a <= d <= b for d in ds for a, b in RAMADAN + EID)


def run_draw(args: tuple[str, int, int, int]) -> dict:
    name, draw, seed, m = args
    spec, panel = SPECS[name], get_panel(name)
    rng = random.Random(seed * 100003 + draw)
    st = SETTINGS
    k = rng.randint(*spec.sizes)
    start = rng.randint(max(spec.fit_len, 10 * spec.length), panel.n_periods - spec.length)
    treated = draw_group(rng, panel, k, spec.design)
    controls = [i for i in range(panel.n_units) if i not in treated]
    win = Window(panel, start, spec.length, spec.fit_len)
    st = tune(win, controls, k, rng, st)
    f = fit_target(win, treated, controls, st)
    nulls = panel_nulls(placebo_fits(win, controls, k, m, rng, st))
    nulls["naive"] = naive_null(panel, treated, start, spec.length)
    res = {}
    for lift in LIFTS:
        for meth in METHODS:
            r = f.log_ratio(meth, lift)
            s = f.s[meth]
            lo, hi = nulls[meth].interval(r, s, ALPHA)
            res[f"{meth}|{lift}"] = (math.expm1(r), lo, hi, nulls[meth].p_value(r, s))
    return {"draw": draw, "k": k, "zeta": st.zeta, "start": panel.periods[start], "treated": [panel.units[i] for i in treated],
            "pre_rmse": f.pre_rmse["ascm"], "ramadan": _touches_ramadan(panel, start, spec.length, spec.fit_len), "res": res}


def run_planner_set(args: tuple[str, int, int, int, int, int]) -> dict:
    """Plan on history before the split, then inject the planned MDE into held-out windows after it."""
    name, idx, seed, m, n_plan, n_test = args
    spec, panel = SPECS[name], get_panel(name)
    rng = random.Random(seed * 7919 + idx)
    st = SETTINGS
    k = rng.randint(*spec.sizes)
    treated = draw_group(rng, panel, k, spec.design)
    plan_w = [aa_window(panel, s, spec.length, spec.fit_len, treated, m, rng, st)
              for s in history_starts(panel, spec.length, spec.fit_len, n_plan, end=spec.split)]
    curve = power_curve(plan_w)
    mde = mde_from_curve(curve)
    lo, hi = spec.split, panel.n_periods - spec.length
    test_starts = sorted({lo + round(i * (hi - lo) / max(n_test - 1, 1)) for i in range(n_test)})
    hits = []
    if mde is not None:
        ld = math.log1p(mde)
        for s in test_starts:
            w = aa_window(panel, s, spec.length, spec.fit_len, treated, m, rng, st)
            hits.append(abs(ld + w.r0) / w.s >= w.crit)
    return {"k": k, "mde": mde, "planned_power": None if mde is None else curve[int(round(mde * 400))],
            "hits": hits}


def _metrics(draws: list[dict]) -> dict:
    out = {}
    for meth in METHODS:
        out[meth] = {}
        for lift in LIFTS:
            rows = [d["res"][f"{meth}|{lift}"] for d in draws]
            errs = [r[0] - lift for r in rows]
            cov = sum(1 for r in rows if r[1] <= lift <= r[2])
            rej = sum(1 for r in rows if r[3] <= ALPHA)
            n = len(rows)
            out[meth][str(lift)] = {
                "n": n, "bias": sum(errs) / n, "rmse": rmse(errs),
                "coverage": cov / n, "coverage_ci": wilson(cov, n),
                "reject": rej / n, "reject_ci": wilson(rej, n),
                "width": sum(r[2] - r[1] for r in rows) / n,
            }
        allerr = [d["res"][f"{meth}|{lift}"][0] - lift for d in draws for lift in LIFTS]
        out[meth]["pooled_rmse"] = rmse(allerr)
    return out


def _rmse_ratio(draws: list[dict], a: str, b: str, n_boot: int = 2000, seed: int = 1) -> tuple[float, float, float]:
    """Paired cluster bootstrap (resample draws) of pooled RMSE(a) / RMSE(b)."""
    sa = [sum((d["res"][f"{a}|{l}"][0] - l) ** 2 for l in LIFTS) for d in draws]
    sb = [sum((d["res"][f"{b}|{l}"][0] - l) ** 2 for l in LIFTS) for d in draws]
    n = len(draws)
    point = math.sqrt(sum(sa) / sum(sb))
    rng = random.Random(seed)
    vals = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        vals.append(math.sqrt(sum(sa[i] for i in idx) / sum(sb[i] for i in idx)))
    vals.sort()
    return point, vals[int(0.025 * n_boot)], vals[int(0.975 * n_boot) - 1]


def _misses(draws: list[dict], top: int = 8) -> list[dict]:
    rows = []
    for d in draws:
        for lift in LIFTS:
            est, lo, hi, p = d["res"][f"ascm|{lift}"]
            kind = None
            if lift == 0 and p <= ALPHA:
                kind = "false positive"
            elif not (lo <= lift <= hi):
                kind = "interval missed truth"
            if kind:
                rows.append({"draw": d["draw"], "start": d["start"], "k": d["k"], "true_lift": lift, "estimate": est,
                             "lo": lo, "hi": hi, "p": p, "kind": kind, "pre_rmse": d["pre_rmse"],
                             "ramadan": d["ramadan"], "treated": d["treated"]})
    rows.sort(key=lambda r: -abs(r["estimate"] - r["true_lift"]))
    return rows[:top]


def run(quick: bool = False, sims: int | None = None, out_dir: Path | None = None, workers: int | None = None) -> dict:
    t0 = time.time()
    sims = sims or (60 if quick else 600)
    m = 39 if quick else 99
    n_sets, n_plan, n_test = (6, 10, 6) if quick else (40, 16, 8)
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    out_dir = out_dir or ROOT / "results"
    report: dict = {"config": {"sims_per_panel": sims, "lifts": LIFTS, "alpha": ALPHA, "placebo_groups": m,
                               "quick": quick, "planner_sets": n_sets, "planner_plan_windows": n_plan,
                               "planner_test_windows": n_test, "settings": SETTINGS.__dict__,
                               "methods": METHOD_LABELS}, "panels": {}}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for name, spec in SPECS.items():
            draws = list(ex.map(run_draw, [(name, i, 11, m) for i in range(sims)], chunksize=4))
            plans = list(ex.map(run_planner_set, [(name, i, 23, m, n_plan, n_test) for i in range(n_sets)]))
            met = _metrics(draws)
            ratios = {"ascm_vs_did": _rmse_ratio(draws, "ascm", "did"),
                      "ascm_vs_naive": _rmse_ratio(draws, "ascm", "naive"),
                      "scm_vs_did": _rmse_ratio(draws, "scm", "did")}
            hits = [h for p in plans for h in p["hits"]]
            per_set = [sum(p["hits"]) / len(p["hits"]) for p in plans if p["hits"]]
            obs = bootstrap_mean(per_set) if per_set else (float("nan"),) * 3
            mdes = [p["mde"] for p in plans if p["mde"] is not None]
            planner = {"sets": n_sets, "sets_with_mde": len(per_set), "trials": len(hits),
                       "observed_power": obs[0], "observed_power_ci": [obs[1], obs[2]],
                       "planned_power_mean": (sum(p["planned_power"] for p in plans if p["mde"] is not None)
                                              / max(len(mdes), 1)),
                       "median_mde": sorted(mdes)[len(mdes) // 2] if mdes else None}
            a = met["ascm"]
            crit = {
                "a_false_positive": {"value": a["0.0"]["reject"], "ci": a["0.0"]["reject_ci"],
                                     "pass": a["0.0"]["reject"] <= 0.10},
                "b_coverage": {"value": [a[str(l)]["coverage"] for l in LIFTS],
                               "pass": all(0.85 <= a[str(l)]["coverage"] <= 0.95 for l in LIFTS)},
                "c_rmse": {"vs_did": ratios["ascm_vs_did"], "vs_naive": ratios["ascm_vs_naive"],
                           "pass": ratios["ascm_vs_did"][0] <= 0.70 and ratios["ascm_vs_naive"][0] <= 0.70},
                "d_planner": {"value": obs[0], "ci": [obs[1], obs[2]],
                              "pass": per_set != [] and 0.70 <= obs[0] <= 0.90},
            }
            report["panels"][name] = {"label": spec.label, "campaign_length": spec.length, "unit": spec.unit,
                                      "fit_len": spec.fit_len, "treated_sizes": spec.sizes, "metrics": met,
                                      "rmse_ratios": ratios, "planner": planner, "criteria": crit,
                                      "misses": _misses(draws),
                                      "ramadan_draws": sum(1 for d in draws if d["ramadan"]),
                                      "ramadan_rmse": {meth: rmse([d["res"][f"{meth}|{l}"][0] - l for d in draws
                                                                   if d["ramadan"] for l in LIFTS]) for meth in METHODS}}
    report["seconds"] = round(time.time() - t0, 1)
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = "eval_quick" if quick else "eval"
    (out_dir / f"{tag}.json").write_text(json.dumps(report, indent=1))
    (out_dir / f"{tag}.md").write_text(to_markdown(report))
    return report


def pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%"


def to_markdown(rep: dict) -> str:
    c = rep["config"]
    lines = [f"# Monte Carlo evaluation ({'quick' if c['quick'] else 'full'})", "",
             f"{c['sims_per_panel']} simulated campaigns per panel, lifts {', '.join(pct(l, 0) for l in c['lifts'])}"
             f" injected into random treated groups; {c['placebo_groups']} size-matched placebo groups per campaign;"
             f" alpha {c['alpha']}. Runtime {rep['seconds']} s.", ""]
    for name, p in rep["panels"].items():
        lines += [f"## {p['label']}", f"Campaign length {p['campaign_length']} {p['unit']}, "
                  f"{p['treated_sizes'][0]}-{p['treated_sizes'][1]} treated regions.", "",
                  "| Method | Bias (pp) | RMSE (pp) | Coverage 0/2/5/10% | False-pos. @0% | Power @2/5/10% |",
                  "|---|---|---|---|---|---|"]
        for meth in METHODS:
            mm = p["metrics"][meth]
            lines.append(
                f"| {c['methods'][meth]} | {100 * sum(mm[str(l)]['bias'] for l in LIFTS) / 4:+.2f} | "
                f"{100 * mm['pooled_rmse']:.2f} | {' / '.join(pct(mm[str(l)]['coverage'], 0) for l in LIFTS)} | "
                f"{pct(mm['0.0']['reject'])} | {' / '.join(pct(mm[str(l)]['reject'], 0) for l in LIFTS[1:])} |")
        cr = p["criteria"]
        r1, r2 = cr["c_rmse"]["vs_did"], cr["c_rmse"]["vs_naive"]
        ok = lambda b: "PASS" if b else "FAIL"
        lines += ["", "Pass criteria (ASCM):",
                  f"- (a) false-positive rate {pct(cr['a_false_positive']['value'])} "
                  f"(95% CI {pct(cr['a_false_positive']['ci'][0])}-{pct(cr['a_false_positive']['ci'][1])}): "
                  f"{ok(cr['a_false_positive']['pass'])}",
                  f"- (b) coverage {' / '.join(pct(v) for v in cr['b_coverage']['value'])}: "
                  f"{ok(cr['b_coverage']['pass'])}",
                  f"- (c) RMSE ratio vs DiD {r1[0]:.2f} (95% CI {r1[1]:.2f}-{r1[2]:.2f}), vs naive {r2[0]:.2f} "
                  f"({r2[1]:.2f}-{r2[2]:.2f}): {ok(cr['c_rmse']['pass'])}",
                  f"- (d) observed power at the planned MDE {pct(cr['d_planner']['value'])} "
                  f"(95% CI {pct(cr['d_planner']['ci'][0])}-{pct(cr['d_planner']['ci'][1])}), "
                  f"median planned MDE {pct(p['planner']['median_mde'] or float('nan'))}: "
                  f"{ok(cr['d_planner']['pass'])}", "",
                  "Largest ASCM misses:", "", "| Start | Regions | True | Estimate | 90% interval | Note |",
                  "|---|---|---|---|---|---|"]
        for ms in p["misses"]:
            lines.append(f"| {ms['start']} | {ms['k']} | {pct(ms['true_lift'], 0)} | {pct(ms['estimate'])} | "
                         f"{pct(ms['lo'])} to {pct(ms['hi'])} | {ms['kind']}{', Ramadan/Eid' if ms['ramadan'] else ''} |")
        lines.append("")
    return "\n".join(lines)
