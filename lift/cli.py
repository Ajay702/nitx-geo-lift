"""Command line: synth, plan, readout, eval, demo.

  python3 -m lift synth                      write the labelled Riyadh panel + the demo campaign scenario
  python3 -m lift plan --treated "Al Malqa,Al Yasmin,..." --lengths 7,14,21,28
  python3 -m lift readout --panel data/riyadh/campaign_orders.csv --treated ... --start 2026-03-29 --days 14
  python3 -m lift eval [--quick]             Monte Carlo benchmark with injected lifts
  python3 -m lift demo                       everything the web page needs (synth + plan + readout + export)
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from . import evaluate, planner, readout, synth
from .estimators import Settings
from .panel import Panel, load_long_csv, load_meridian, write_long_csv

ROOT = Path(__file__).resolve().parent.parent
RIYADH_DIR = ROOT / "data" / "riyadh"

# The demo scenario. The brand is invented; the true lift is known because we inject it.
SCENARIO = {
    "brand": {"en": "Tannour Burger (fictional)", "ar": "تنّور برجر (اسم افتراضي)"},
    "placements": "Restaurant and mall screens in 6 north Riyadh districts",
    "treated": ["Al Malqa", "Al Yasmin", "Hittin", "Al Narjis", "Al Sahafa", "Al Aqiq"],
    "start": "2026-03-29", "days": 14, "spend_sar": 60000, "true_lift": 0.06, "impressions": 1_940_000,
    "screens": 46,
}


def load_panel(spec: str, kpi: str = "orders") -> Panel:
    if spec == "meridian":
        return load_meridian(ROOT / "data" / "meridian" / "geo_all_channels.csv")
    if spec == "riyadh":
        return synth.generate(seed=7)[0]
    return load_long_csv(spec, kpi)


def cmd_synth(seed: int = 7) -> dict:
    panel, sales, meta = synth.generate(seed=seed)
    write_long_csv(panel, RIYADH_DIR / "riyadh_orders.csv", {"sales_sar": sales})
    rows = [panel.index(u) for u in SCENARIO["treated"]]
    s0 = panel.period_index(SCENARIO["start"])
    lifted = synth.inject(panel.values, rows, s0, SCENARIO["days"], SCENARIO["true_lift"])
    lifted_sales = synth.inject(sales, rows, s0, SCENARIO["days"], SCENARIO["true_lift"])
    camp = Panel(panel.name, panel.kpi, panel.freq, panel.units, panel.periods, lifted, panel.labels_ar)
    write_long_csv(camp, RIYADH_DIR / "campaign_orders.csv", {"sales_sar": lifted_sales})
    truth = {"scenario": SCENARIO, "seed": seed, "params": synth.PARAMS, "districts": meta,
             "true_incremental_orders": sum(lifted[i][t] - panel.values[i][t] for i in rows
                                            for t in range(s0, s0 + SCENARIO["days"])),
             "true_incremental_sales": sum(lifted_sales[i][t] - sales[i][t] for i in rows
                                           for t in range(s0, s0 + SCENARIO["days"]))}
    (RIYADH_DIR / "ground_truth.json").write_text(json.dumps(truth, indent=1, ensure_ascii=False))
    print(f"wrote {RIYADH_DIR}/riyadh_orders.csv, campaign_orders.csv (true lift {SCENARIO['true_lift']:.0%} "
          f"on {len(rows)} districts from {SCENARIO['start']}), ground_truth.json")
    return truth


def cmd_plan(panel: Panel, treated: list[str], lengths: list[int], fit_len: int, end: str | None,
             table: bool, windows: int = 16, m: int = 49) -> dict:
    rows = [panel.index(u) for u in treated]
    end_i = panel.period_index(end) if end else None
    res = planner.plan_for_set(panel, rows, lengths, fit_len, n_windows=windows, m=m, end=end_i)
    unit = "days" if panel.freq == "D" else "weeks"
    print(f"Power for {len(rows)} treated regions ({', '.join(treated)}), alpha 0.10, "
          f"{windows} historical windows each\n")
    show = [0.02, 0.03, 0.05, 0.075, 0.10, 0.15, 0.20]
    print(f"{'length':>10} | {'MDE (80%)':>9} | " + " | ".join(f"{d:>5.1%}" for d in show))
    for L, r in res.items():
        cells = " | ".join(f"{r['curve'][int(round(d * 400))]:>5.0%}" for d in show)
        mde = f"{r['mde']:.1%}" if r["mde"] is not None else ">40%"
        print(f"{L:>4} {unit:<5} | {mde:>9} | {cells}")
    out = {"treated": treated, "lengths": lengths, "unit": unit, "grid": planner.GRID,
           "per_length": {str(L): {"mde": r["mde"], "curve": r["curve"], "aa_errors": r["aa_errors"]}
                          for L, r in res.items()}}
    if table:
        sizes = [2, 4, 6, 8, 10, 12]
        tab = mde_table_parallel(panel, sizes, lengths, fit_len)
        print(f"\nMDE for any n regions from the panel (rows) x campaign length (columns):")
        print(f"{'regions':>8} | " + " | ".join(f"{L:>3} {unit[0]}" for L in lengths))
        for n in sizes:
            print(f"{n:>8} | " + " | ".join(f"{tab[(n, L)]:>5.1%}" if tab[(n, L)] else "  >40%" for L in lengths))
        out["table"] = {"sizes": sizes, "lengths": lengths,
                        "mde": [[tab[(n, L)] for L in lengths] for n in sizes]}
    return out


def _table_cell(args):
    spec, n, L, fit_len = args
    panel = load_panel(spec)
    return (n, L), planner.mde_table(panel, [n], [L], fit_len, n_windows=8, m=40, seed=n * 100 + L)[(n, L)]


def mde_table_parallel(panel: Panel, sizes, lengths, fit_len):
    from concurrent.futures import ProcessPoolExecutor

    spec = panel.name if panel.name in ("riyadh", "meridian") else None
    if spec is None:
        return planner.mde_table(panel, sizes, lengths, fit_len)
    with ProcessPoolExecutor() as ex:
        return dict(ex.map(_table_cell, [(spec, n, L, fit_len) for n in sizes for L in lengths]))


def cmd_readout(panel_path: str, treated: list[str], start: str, days: int, spend: float | None, brand,
                out_dir: Path, fit_len: int = 168, sales_col: str | None = "sales_sar") -> dict:
    panel = load_long_csv(panel_path, "orders")
    res = readout.estimate(panel, treated, start, days, fit_len=fit_len)
    sales = None
    if sales_col:
        try:
            sales = readout.estimate(load_long_csv(panel_path, sales_col), treated, start, days, fit_len=fit_len)
        except ValueError:
            sales = None
    paths = readout.write_reports(res, out_dir, brand, spend, sales)
    a = res["methods"]["ascm"]
    print(f"Augmented SCM: {a['lift']:+.1%} (90% interval {a['lo']:+.1%} to {a['hi']:+.1%}, p={a['p']:.3f}), "
          f"{a['incremental']:,.0f} incremental orders ({a['incremental_lo']:,.0f} to {a['incremental_hi']:,.0f})")
    for k, v in res["methods"].items():
        print(f"  {k:6} {v['lift']:+.1%}  [{v['lo']:+.1%}, {v['hi']:+.1%}]  p={v['p']:.3f}")
    print("wrote " + ", ".join(str(p) for p in paths))
    return {"orders": res, "sales": sales}


def _jsonable(x):
    if isinstance(x, float):
        return None if math.isnan(x) or math.isinf(x) else round(x, 6)
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    return x


def cmd_demo() -> None:
    truth = cmd_synth()
    sc = SCENARIO
    panel = load_panel("riyadh")  # same numbers as riyadh_orders.csv (seed 7), named so the table runs in parallel
    plan = cmd_plan(panel, sc["treated"], [7, 14, 21, 28], 168, sc["start"], table=True)
    ro = cmd_readout(str(RIYADH_DIR / "campaign_orders.csv"), sc["treated"], sc["start"], sc["days"],
                     sc["spend_sar"], sc["brand"], ROOT / "reports")
    web = ROOT / "public" / "reports"
    readout.write_reports(ro["orders"], web, sc["brand"], sc["spend_sar"], ro["sales"])
    demo = {"scenario": sc, "truth": {"lift": sc["true_lift"], "incremental_orders": truth["true_incremental_orders"],
                                      "incremental_sales": truth["true_incremental_sales"]},
            "plan": plan, "readout": ro["orders"], "readout_sales": ro["sales"],
            "districts": [{"en": u, "ar": panel.labels_ar.get(u, "")} for u in panel.units]}
    out = ROOT / "src" / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "demo.json").write_text(json.dumps(_jsonable(demo), ensure_ascii=False))
    (ROOT / "results" / "demo.json").write_text(json.dumps(_jsonable(demo), ensure_ascii=False, indent=1))
    export_eval()
    print(f"wrote {out}/demo.json")


def export_eval() -> None:
    out = ROOT / "src" / "data"
    out.mkdir(parents=True, exist_ok=True)
    for tag in ("eval", "eval_quick"):
        src = ROOT / "results" / f"{tag}.json"
        if src.exists():
            (out / "eval.json").write_text(json.dumps(_jsonable(json.loads(src.read_text()))))
            print(f"exported {src.name} -> src/data/eval.json")
            return


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m lift", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("synth", help="write the labelled synthetic Riyadh panel")
    s.add_argument("--seed", type=int, default=7)
    p = sub.add_parser("plan", help="power curve and MDE table before a campaign")
    p.add_argument("--panel", default="riyadh", help="riyadh | meridian | path to long CSV (region,date,orders)")
    p.add_argument("--treated", required=True, help="comma-separated region names")
    p.add_argument("--lengths", default="7,14,21,28")
    p.add_argument("--fit-len", type=int, default=None)
    p.add_argument("--end", default=None, help="plan with history up to this date (default: all data)")
    p.add_argument("--table", action="store_true", help="also tabulate MDE by number of regions x length")
    r = sub.add_parser("readout", help="estimate lift after a campaign and write EN/AR HTML")
    r.add_argument("--panel", default=str(RIYADH_DIR / "campaign_orders.csv"))
    r.add_argument("--treated", default=",".join(SCENARIO["treated"]))
    r.add_argument("--start", default=SCENARIO["start"])
    r.add_argument("--days", type=int, default=SCENARIO["days"])
    r.add_argument("--spend", type=float, default=SCENARIO["spend_sar"])
    r.add_argument("--brand", default=SCENARIO["brand"]["en"])
    r.add_argument("--out", default=str(ROOT / "reports"))
    e = sub.add_parser("eval", help="Monte Carlo benchmark with injected lifts")
    e.add_argument("--quick", action="store_true")
    e.add_argument("--sims", type=int)
    sub.add_parser("demo", help="synth + plan + readout + export JSON for the web page")
    sub.add_parser("export", help="copy results/eval.json into the web app")
    a = ap.parse_args(argv)

    if a.cmd == "synth":
        cmd_synth(a.seed)
    elif a.cmd == "plan":
        panel = load_panel(a.panel)
        fit_len = a.fit_len or (168 if panel.freq == "D" else 52)
        lengths = [int(x) for x in a.lengths.split(",")]
        res = cmd_plan(panel, [t.strip() for t in a.treated.split(",")], lengths, fit_len, a.end, a.table)
        (ROOT / "results").mkdir(exist_ok=True)
        (ROOT / "results" / "plan.json").write_text(json.dumps(_jsonable(res)))
    elif a.cmd == "readout":
        brand = SCENARIO["brand"] if a.brand == SCENARIO["brand"]["en"] else a.brand
        cmd_readout(a.panel, [t.strip() for t in a.treated.split(",")], a.start, a.days, a.spend, brand,
                    Path(a.out))
    elif a.cmd == "eval":
        rep = evaluate.run(quick=a.quick, sims=a.sims)
        print(evaluate.to_markdown(rep))
        print("wrote results/" + ("eval_quick" if a.quick else "eval") + ".json/.md")
        # Regression guard for the check command: loose bounds that a broken estimator or inference would fail.
        bad = [f"{k}: {msg}" for k, p in rep["panels"].items() for ok, msg in [
            (p["metrics"]["ascm"]["pooled_rmse"] < p["metrics"]["naive"]["pooled_rmse"], "ASCM not better than naive"),
            (p["metrics"]["ascm"]["0.0"]["reject"] <= 0.25, "false-positive rate above 25%"),
            (p["metrics"]["ascm"]["0.05"]["coverage"] >= 0.70, "coverage below 70%")] if not ok]
        if bad:
            print("REGRESSION: " + "; ".join(bad))
            return 1
    elif a.cmd == "demo":
        cmd_demo()
    elif a.cmd == "export":
        export_eval()
    return 0
