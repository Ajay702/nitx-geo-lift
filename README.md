# Screens-to-orders lift engine (unofficial demo for Nitx)

A geo-incrementality engine for DOOH campaigns: plan how many districts and days a campaign needs, then report the extra
orders the screens caused, with a placebo-calibrated 90% interval, as an English and Arabic one-page readout.
Unofficial demo built only from public information. It is not affiliated with Nitx and uses none of its code or data.

## The problem
Nitx reports impressions, screen reach and audience for screen campaigns ([nitx.io](https://nitx.io); the
[Wamda seed round article](https://www.wamda.com/2026/12/saudi-arabia-nitx-secures-4-million-seed-round)), but there is
no lift or attribution claim. Buyers name measurement uncertainty as the biggest barrier to DOOH budgets, and only 14% use
incrementality ([ExchangeWire, April 2026](https://www.exchangewire.com/blog/2026/04/16/measurement-biggest-barrier-to-dooh-investment-azerion-finds-its-partly-a-perception-problem/)).
Nitx sells screens together with delivery-app placements, so district-level order totals already exist next to the screens.

## What the demo shows
`npm install && npm run dev`, then open http://localhost:5173. The page reads top to bottom:
1. A 14-day campaign in 6 north Riyadh districts right after Eid: a before/after comparison says +9.9%, while the engine
   says +5.6% (90% interval +3.5% to +7.8%). The true injected lift is +6.0%.
2. The planner: minimum detectable lift by number of districts x campaign days (6 districts x 14 days: +3.5%).
3. The bilingual readout the advertiser receives (`reports/readout_en.html`, `reports/readout_ar.html`).
4. The Monte Carlo evaluation, including where it fails.

## How it works (`lift/`, Python 3 standard library only)
- `estimators.py`: each region is divided by its pre-period mean, so one Gram matrix per window serves the treated group
  and every placebo group. Naive pre/post, DiD, synthetic control (simplex weights by accelerated projected gradient,
  `linalg.py`) and ridge-augmented SCM (Ben-Michael, Feller and Rothstein 2021, in dual form). An L2 penalty on the
  weights is chosen per window by blocked cross-validation on control groups, so noisy panels fall back to equal weights.
- `inference.py`: in-space placebo groups of the same size as the treated group (single-region placebos give intervals far
  too wide for an average of six districts), conformal order statistics for the 90% interval, and a two-sided p-value.
  The naive baseline gets in-time placebos.
- `planner.py`: slides fake campaigns over history. An injected lift only shifts log(1+estimate), so power at every lift
  comes from the same fits. MDE = smallest lift detected in 80% of windows at alpha 0.10.
- `readout.py` writes the EN + AR (RTL) page; `evaluate.py` is the injected-lift Monte Carlo (Wilson/bootstrap 95% CIs).

```
python3 -m lift plan --treated "Al Malqa,Al Yasmin,Hittin,Al Narjis,Al Sahafa,Al Aqiq" --table
python3 -m lift readout            # the demo campaign; --panel your.csv --treated ... --start ... --days ...
python3 -m lift eval [--quick]     # results/eval.md
python3 -m lift demo               # regenerate everything the page reads
```
Check: `python3 -m unittest discover -s tests -t . && python3 -m lift eval --quick && npm run build`

## Results (full run: 600 campaigns per panel, 99 placebo groups each)
| Panel | ASCM RMSE | DiD | Naive | ASCM vs DiD | False alarms @0% | Coverage | Planner power |
|---|---|---|---|---|---|---|---|
| Riyadh, random districts | 1.42 pp | 1.94 pp | 3.99 pp | 0.73 (0.69-0.78) | 8.8% | 90.3% | 79% (74-84) |
| Riyadh, screen footprint | 1.52 pp | 1.84 pp | 4.27 pp | 0.83 (0.79-0.87) | 9.3% | 89.7% | 69% (65-74) |
| Meridian, weekly | 8.09 pp | 8.09 pp | 10.74 pp | 1.00 (0.97-1.03) | 9.5% | 86.2% | 80% (77-84) |

Against the brief's pass criteria: (a) false alarms <= 10% and (b) coverage in 85-95% pass on all three panels.
(c) ASCM error is 64% lower than before/after on Riyadh (25% on Meridian), but only 27% lower than DiD on Riyadh
(target 30%, CI 22-31%), 17% on the screen-footprint design, and equal on Meridian, whose weekly geos are mostly
independent noise with little shared structure to learn from. (d) The planner's MDE was detected 79% and 80% of the time
on held-out windows (target 80 +/- 10), 69% on the footprint design. Misses cluster in Ramadan/Eid windows and in a few
weeks where the treated group moves in a way no mix of other regions can copy: see `results/eval.md`. Bootstrap and
Wilson 95% intervals in brackets. There is no published baseline for this exact setup, so DiD and naive pre/post on the
same simulations are the comparison.

## Data
- Google Meridian simulated geo data, `geo_all_channels.csv` (40 geos x 156 weeks), Copyright Google LLC, Apache-2.0,
  from github.com/google/meridian. See `data/meridian/LICENSE` and `ATTRIBUTION.md`. Only geo, week and conversions are used.
- Synthetic Riyadh panel (`lift/synth.py`, seed 7): 30 real district names, 730 days of invented daily orders with
  a Fri-Sat weekend, a Ramadan shift and Eid dips, a 27th-of-month payday bump, a summer dip, district trends, shared AR(1)
  city and north-Riyadh factors and AR(1) noise. All parameters are in the file. The brand "Tannour Burger" is invented.

## How it would plug into Nitx
Input: a `region,date,orders` CSV from the advertiser or a delivery-app partner (aggregates only, which fits PDPL limits).
The campaign planner calls `plan` to quote an MDE next to impressions and cost; after the flight `readout` writes the page.

## Honest limits
- Needs about 15+ untreated regions and 16+ weeks of history. On noise-dominated weekly data (Meridian) it only matches DiD.
- It measures everything that changed in the screen districts during the flight (a store opening counts as lift).
- Spillover into control districts biases the lift down. The Riyadh panel is synthetic; real data needs a fresh evaluation.
