"""Post-campaign readout: estimate incremental orders/sales and write a one-page English + Arabic HTML report."""
from __future__ import annotations

import html
import math
import random
import re
from datetime import date
from pathlib import Path

from .estimators import METHODS, Settings, Window, counterfactual_series, fit_target, tune
from .inference import naive_null, panel_nulls, placebo_fits
from .panel import Panel

ALPHA = 0.10


def estimate(panel: Panel, treated: list[str], start: str, days: int, fit_len: int = 168, m: int = 199,
             seed: int = 0, st: Settings | None = None, show_pre: int = 56) -> dict:
    """Run every estimator on a panel that already contains the campaign, with placebo-calibrated intervals."""
    st = st or Settings()
    rows = [panel.index(u) for u in treated]
    s0 = panel.period_index(start)
    win = Window(panel, s0, days, fit_len)
    controls = [i for i in range(panel.n_units) if i not in rows]
    rng = random.Random(seed)
    st = tune(win, controls, len(rows), rng, st)
    f = fit_target(win, rows, controls, st)
    nulls = panel_nulls(placebo_fits(win, controls, len(rows), m, rng, st))
    nulls["naive"] = naive_null(panel, rows, s0, days)
    level = win.level(rows)
    observed = level * f.y
    methods = {}
    for k in METHODS:
        r, s = f.log_ratio(k), f.s[k]
        lo, hi = nulls[k].interval(r, s, ALPHA)
        lift = math.expm1(r)
        methods[k] = {"lift": lift, "lo": lo, "hi": hi, "p": nulls[k].p_value(r, s),
                      "incremental": observed - observed / (1 + lift),
                      "incremental_lo": observed - observed / (1 + lo),
                      "incremental_hi": observed - observed / (1 + hi),
                      "counterfactual": observed / (1 + lift)}
    t0 = max(0, s0 - show_pre)
    t1 = s0 + days
    obs_series = [sum(panel.values[i][t] for i in rows) for t in range(t0, t1)]
    cf_series = counterfactual_series(win, rows, f, "ascm", t0, t1)
    a = methods["ascm"]
    band = [(c * (1 + a["lift"]) / (1 + a["hi"]), c * (1 + a["lift"]) / (1 + a["lo"])) for c in cf_series[s0 - t0:]]
    pre_obs, pre_cf = obs_series[: s0 - t0], cf_series[: s0 - t0]
    mape = sum(abs(o - c) / o for o, c in zip(pre_obs, pre_cf)) / len(pre_obs)
    weights = sorted(((panel.units[j], w) for j, w in zip(f.donors, f.w_scm) if w > 0.005), key=lambda x: -x[1])
    return {
        "panel": panel.name, "kpi": panel.kpi, "treated": treated,
        "treated_ar": [panel.labels_ar.get(u, u) for u in treated],
        "start": start, "end": panel.periods[s0 + days - 1], "days": days, "fit_len": fit_len,
        "placebo_groups": len(nulls["ascm"].t), "zeta": st.zeta, "observed": observed, "methods": methods,
        "pre_fit_mape": mape, "pre_fit_rmse": f.pre_rmse["ascm"],
        "weights": [{"region": u, "region_ar": panel.labels_ar.get(u, u), "weight": w} for u, w in weights],
        "series": {"dates": panel.periods[t0:t1], "observed": obs_series, "counterfactual": cf_series,
                   "naive_baseline": level * f.cf["naive"] / days, "launch_index": s0 - t0,
                   "band": band},
    }


# ----------------------------------------------------------------------------------------------- HTML rendering
AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
             "ديسمبر"]
EN_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _d(iso: str, lang: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {AR_MONTHS[d.month - 1]} {d.year}" if lang == "ar" else f"{d.day} {EN_MONTHS[d.month - 1]} {d.year}"


def _n(x: float) -> str:
    return f"{round(x):,}"


def _p(x: float, sign: bool = True) -> str:
    return f"{100 * x:+.1f}%" if sign else f"{100 * x:.1f}%"


T = {
    "en": {
        "title": "Campaign lift readout", "dir": "ltr",
        "headline": "The screens added about {inc} orders over {days} days",
        "sub": "That is {lift} more orders than the synthetic control predicted for the {n} screen districts. "
               "90% interval: {lo} to {hi} orders ({lop} to {hip}). p = {p}.",
        "nolift": "No clear lift: the estimate is {inc} orders over {days} days",
        "k_inc": "Incremental orders", "k_sales": "Incremental sales", "k_cpo": "Cost per incremental order",
        "k_lift": "Lift vs. counterfactual", "sar": "SAR",
        "c_title": "Daily orders in the screen districts",
        "l_obs": "Observed", "l_cf": "Synthetic control: expected without the screens", "l_band": "90% interval",
        "l_camp": "Campaign",
        "fit": "Pre-period fit: over the {T} days before launch the synthetic control tracked the screen districts "
               "within {mape} per day on average.",
        "naive": "A plain before/after comparison of the same districts would have reported {naive}, "
                 "because it cannot separate the screens from the calendar.",
        "controls": "Control districts in the synthetic control",
        "camp": "Campaign", "districts": "Screen districts", "dates": "Dates", "spend": "Media spend",
        "method": "How it was measured: augmented synthetic control on daily order totals per district. The interval "
                  "comes from refitting {M} placebo groups of control districts the same size as the screen group. "
                  "Only aggregated district totals were used, no user-level data.",
        "foot": "Unofficial demo with synthetic data. Brand and figures are invented.",
    },
    "ar": {
        "title": "تقرير الأثر الإضافي للحملة", "dir": "rtl",
        "headline": "أضافت الشاشات نحو {inc} طلب خلال {days} يومًا",
        "sub": "أي زيادة قدرها {lift} في الطلبات مقارنة بما توقعته المجموعة الضابطة الاصطناعية في {n} أحياء "
               "بها شاشات. فترة الثقة 90%: من {lo} إلى {hi} طلب (من {lop} إلى {hip}). القيمة الاحتمالية: {p}.",
        "nolift": "لا يوجد أثر واضح: التقدير {inc} طلب خلال {days} يومًا",
        "k_inc": "الطلبات الإضافية", "k_sales": "المبيعات الإضافية", "k_cpo": "تكلفة الطلب الإضافي",
        "k_lift": "الزيادة مقارنة بالمتوقع", "sar": "ريال",
        "c_title": "الطلبات اليومية في أحياء الشاشات",
        "l_obs": "الفعلي", "l_cf": "المجموعة الضابطة الاصطناعية: المتوقع دون الشاشات", "l_band": "فترة الثقة 90%",
        "l_camp": "فترة الحملة",
        "fit": "جودة المطابقة قبل الحملة: خلال {T} يومًا قبل الإطلاق تتبّعت المجموعة الضابطة الاصطناعية أحياء "
               "الشاشات بفارق يومي متوسطه {mape}.",
        "naive": "لو قورنت الأحياء نفسها قبل الحملة وبعدها مقارنة بسيطة لظهرت زيادة قدرها {naive}، "
                 "لأن هذه المقارنة لا تفصل أثر الشاشات عن أثر التقويم.",
        "controls": "الأحياء الضابطة في المجموعة الاصطناعية",
        "camp": "الحملة", "districts": "أحياء الشاشات", "dates": "الفترة", "spend": "الإنفاق الإعلاني",
        "method": "طريقة القياس: التحكم الاصطناعي المعزَّز على إجمالي الطلبات اليومية لكل حي. حُسبت فترة الثقة "
                  "بإعادة تقدير {M} مجموعة وهمية من الأحياء الضابطة بحجم مجموعة الشاشات نفسه. "
                  "استُخدمت إجماليات الأحياء فقط، دون أي بيانات على مستوى المستخدم.",
        "foot": "عرض توضيحي غير رسمي ببيانات اصطناعية. العلامة التجارية والأرقام افتراضية.",
    },
}


def chart_svg(series: dict, lang: str, width: int = 760, height: int = 260) -> str:
    t = T[lang]
    obs, cf, band = series["observed"], series["counterfactual"], series["band"]
    n, s0 = len(obs), series["launch_index"]
    lo_v = min(min(obs), min(cf), min(b[0] for b in band))
    hi_v = max(max(obs), max(cf), max(b[1] for b in band))
    pad = (hi_v - lo_v) * 0.08
    lo_v, hi_v = lo_v - pad, hi_v + pad
    L, R, Tp, B = 56, 12, 12, 28
    x = lambda i: L + (width - L - R) * i / (n - 1)
    y = lambda v: Tp + (height - Tp - B) * (1 - (v - lo_v) / (hi_v - lo_v))
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="{html.escape(t["c_title"])}" '
             f'style="direction:ltr;font-family:inherit">']
    parts.append(f'<rect x="{x(s0) - 0.5:.1f}" y="{Tp}" width="{x(n - 1) - x(s0) + 0.5:.1f}" '
                 f'height="{height - Tp - B}" fill="#f1f0ee"/>')
    step = 10 ** math.floor(math.log10((hi_v - lo_v) / 4))
    for mult in (1, 2, 5, 10):
        if (hi_v - lo_v) / (step * mult) <= 5:
            step *= mult
            break
    v = math.ceil(lo_v / step) * step
    while v < hi_v:
        parts.append(f'<line x1="{L}" x2="{width - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#e7e5e4"/>')
        parts.append(f'<text x="{L - 8}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="11" fill="#6b6560">'
                     f'{_n(v)}</text>')
        v += step
    for i in range(0, n, 14 if n > 40 else 7):
        d = date.fromisoformat(series["dates"][i])
        lab = f"{d.day} {AR_MONTHS[d.month - 1] if lang == 'ar' else EN_MONTHS[d.month - 1]}"
        parts.append(f'<text x="{x(i):.1f}" y="{height - 8}" text-anchor="middle" font-size="11" fill="#6b6560">'
                     f'{lab}</text>')
    up = " ".join(f"{x(s0 + i):.1f},{y(b[1]):.1f}" for i, b in enumerate(band))
    dn = " ".join(f"{x(s0 + i):.1f},{y(b[0]):.1f}" for i, b in reversed(list(enumerate(band))))
    parts.append(f'<polygon points="{up} {dn}" fill="#1e4fa8" fill-opacity="0.12"/>')
    pts = lambda vals, off=0: " ".join(f"{x(off + i):.1f},{y(v):.1f}" for i, v in enumerate(vals))
    parts.append(f'<polyline points="{pts(cf)}" fill="none" stroke="#1e4fa8" stroke-width="1.6" '
                 f'stroke-dasharray="5 3"/>')
    parts.append(f'<polyline points="{pts(obs)}" fill="none" stroke="#1c1917" stroke-width="1.6"/>')
    parts.append("</svg>")
    return "".join(parts)


_NUM = re.compile(r"[+\-−]?\d[\d,]*(?:\.\d+)?%?")


def _bidi(text: str, lang: str) -> str:
    """Escape text; in Arabic, isolate numbers so '+5.6%' is not reordered to '5.6%+'."""
    esc = html.escape(text)
    if lang != "ar":
        return esc
    return _NUM.sub(lambda m: f'<span class="n">\u2066{m.group(0)}\u2069</span>', esc)


def render_html(res: dict, lang: str, brand: str | dict, spend: float | None, sales: dict | None = None) -> str:
    t = T[lang]
    brand = brand.get(lang, brand.get("en", "")) if isinstance(brand, dict) else brand
    a = res["methods"]["ascm"]
    n = len(res["treated"])
    sig = a["p"] <= ALPHA and a["lo"] > 0
    head = (t["headline"] if sig else t["nolift"]).format(inc=_n(a["incremental"]), days=res["days"])
    sub = t["sub"].format(lift=_p(a["lift"]), n=n, lo=_n(a["incremental_lo"]), hi=_n(a["incremental_hi"]),
                          lop=_p(a["lo"]), hip=_p(a["hi"]), p=f"{a['p']:.3f}")
    kpis = [(t["k_inc"], _n(a["incremental"]), f"{_n(a['incremental_lo'])} – {_n(a['incremental_hi'])}")]
    if sales:
        sa = sales["methods"]["ascm"]
        kpis.append((t["k_sales"], f"{_n(sa['incremental'])} {t['sar']}",
                     f"{_n(sa['incremental_lo'])} – {_n(sa['incremental_hi'])}"))
    if spend and a["incremental"] > 0:
        cpo_hi = spend / a["incremental_lo"] if a["incremental_lo"] > 0 else None
        kpis.append((t["k_cpo"], f"{spend / a['incremental']:.1f} {t['sar']}",
                     f"{spend / a['incremental_hi']:.1f} – {cpo_hi:.1f}" if cpo_hi else "—"))
    kpis.append((t["k_lift"], _p(a["lift"]), f"{_p(a['lo'])} – {_p(a['hi'])}"))
    names = res["treated_ar"] if lang == "ar" else res["treated"]
    sep = "، " if lang == "ar" else ", "
    dates = f"{_d(res['start'], lang)} – {_d(res['end'], lang)}"
    w_rows = "".join(
        f'<tr><td>{html.escape(w["region_ar"] if lang == "ar" else w["region"])}</td>'
        f'<td class="num">{100 * w["weight"]:.0f}%</td></tr>' for w in res["weights"][:8])
    kpi_html = "".join(f'<div class="kpi"><div class="kl">{html.escape(k)}</div><div class="kv">{_bidi(v, lang)}</div>'
                       f'<div class="ki">90%: {iv}</div></div>' for k, v, iv in kpis)
    font = ('"IBM Plex Sans Arabic", "IBM Plex Sans", "Geeza Pro", system-ui, sans-serif'
            if lang == "ar" else '"IBM Plex Sans", -apple-system, "Segoe UI", system-ui, sans-serif')
    return f"""<!doctype html>
<html lang="{lang}" dir="{t['dir']}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(t['title'])} · {html.escape(brand)}</title>
<style>
@font-face{{font-family:"IBM Plex Sans";font-weight:400;src:local("IBM Plex Sans"),url(fonts/ibm-plex-sans-latin-400-normal.woff2) format("woff2")}}
@font-face{{font-family:"IBM Plex Sans";font-weight:600;src:local("IBM Plex Sans SemiBold"),url(fonts/ibm-plex-sans-latin-600-normal.woff2) format("woff2")}}
@font-face{{font-family:"IBM Plex Sans Arabic";font-weight:400;src:local("IBM Plex Sans Arabic"),url(fonts/ibm-plex-sans-arabic-arabic-400-normal.woff2) format("woff2")}}
@font-face{{font-family:"IBM Plex Sans Arabic";font-weight:600;src:local("IBM Plex Sans Arabic SemiBold"),url(fonts/ibm-plex-sans-arabic-arabic-600-normal.woff2) format("woff2")}}
body{{margin:0;background:#fafaf9;color:#1c1917;font-family:{font};font-size:15px;line-height:1.55}}
.page{{max-width:820px;margin:0 auto;padding:36px 32px 28px;background:#fff;border-inline:1px solid #e7e5e4;min-height:100vh;box-sizing:border-box}}
.eyebrow{{color:#6b6560;font-size:13px;margin:0 0 6px}}
h1{{font-size:24px;font-weight:600;margin:0 0 8px;line-height:1.3}}
.sub{{color:#44403c;margin:0 0 22px}}
.kpis{{display:grid;grid-template-columns:repeat({len(kpis)},1fr);border:1px solid #e7e5e4;border-radius:8px;margin-bottom:22px}}
.kpi{{padding:12px 14px;border-inline-start:1px solid #e7e5e4}}.kpi:first-child{{border-inline-start:0}}
.kl{{font-size:13px;color:#6b6560}}.kv{{font-size:20px;font-weight:600;font-variant-numeric:tabular-nums}}
.ki{{font-size:12px;color:#6b6560;font-variant-numeric:tabular-nums;direction:ltr;text-align:start}}
h2{{font-size:15px;font-weight:600;margin:20px 0 6px}}
.legend{{display:flex;gap:18px;font-size:12.5px;color:#44403c;margin:4px 0 0;flex-wrap:wrap}}
.sw{{display:inline-block;width:18px;height:0;border-top:2px solid #1c1917;vertical-align:middle;margin-inline-end:6px}}
.sw.cf{{border-top:2px dashed #1e4fa8}}.sw.band{{height:9px;border:0;background:rgba(30,79,168,.15)}}.sw.camp{{height:9px;border:0;background:#f1f0ee}}
.cols{{display:grid;grid-template-columns:1.3fr 1fr;gap:28px}}
.n{{unicode-bidi:isolate;direction:ltr}} p{{margin:0 0 10px}} .muted{{color:#6b6560;font-size:13.5px}}
table{{border-collapse:collapse;width:100%;font-size:14px}} td{{padding:4px 0;border-bottom:1px solid #f1f0ee}}
td.num{{text-align:end;font-variant-numeric:tabular-nums}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;margin:0;font-size:14px}} dt{{color:#6b6560}} dd{{margin:0}}
footer{{margin-top:24px;padding-top:12px;border-top:1px solid #e7e5e4;color:#6b6560;font-size:12.5px}}
</style></head><body><div class="page">
<p class="eyebrow">{html.escape(t['title'])} · {html.escape(brand)}</p>
<h1>{_bidi(head, lang)}</h1>
<p class="sub">{_bidi(sub, lang)}</p>
<div class="kpis">{kpi_html}</div>
<h2>{html.escape(t['c_title'])}</h2>
{chart_svg(res['series'], lang)}
<div class="legend"><span><i class="sw"></i>{t['l_obs']}</span><span><i class="sw cf"></i>{t['l_cf']}</span>
<span><i class="sw band"></i>{t['l_band']}</span><span><i class="sw camp"></i>{t['l_camp']}</span></div>
<div class="cols" style="margin-top:18px">
<div>
<p>{_bidi(t['fit'].format(T=res['fit_len'], mape=_p(res['pre_fit_mape'], False)), lang)}</p>
<p>{_bidi(t['naive'].format(naive=_p(res['methods']['naive']['lift'])), lang)}</p>
<h2>{t['camp']}</h2>
<dl><dt>{t['districts']}</dt><dd>{html.escape(sep.join(names))}</dd>
<dt>{t['dates']}</dt><dd>{dates}</dd>
{f"<dt>{t['spend']}</dt><dd>{_n(spend)} {t['sar']}</dd>" if spend else ""}</dl>
</div>
<div><h2 style="margin-top:0">{t['controls']}</h2><table>{w_rows}</table></div>
</div>
<p class="muted" style="margin-top:18px">{_bidi(t['method'].format(M=res['placebo_groups']), lang)}</p>
<footer>{html.escape(t['foot'])}</footer>
</div></body></html>
"""


def write_reports(res: dict, out_dir: str | Path, brand: str | dict, spend: float | None, sales: dict | None = None,
                  stem: str = "readout") -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    fonts = Path(__file__).resolve().parent.parent / "reports" / "fonts"
    if fonts.is_dir() and fonts.resolve() != (out / "fonts").resolve():
        import shutil

        shutil.copytree(fonts, out / "fonts", dirs_exist_ok=True)
    paths = []
    for lang in ("en", "ar"):
        p = out / f"{stem}_{lang}.html"
        p.write_text(render_html(res, lang, brand, spend, sales), encoding="utf-8")
        paths.append(p)
    return paths
