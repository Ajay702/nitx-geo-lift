# Monte Carlo evaluation (full)

600 simulated campaigns per panel, lifts 0%, 2%, 5%, 10% injected into random treated groups; 99 size-matched placebo groups per campaign; alpha 0.1. Runtime 1956.3 s.

## Synthetic Riyadh districts, daily orders (30 x 730 days)
Campaign length 14 days, 4-8 treated regions.

| Method | Bias (pp) | RMSE (pp) | Coverage 0/2/5/10% | False-pos. @0% | Power @2/5/10% |
|---|---|---|---|---|---|
| Naive pre/post | +0.50 | 3.99 | 88% / 88% / 88% / 88% | 8.3% | 13% / 31% / 75% |
| Difference-in-differences | +0.24 | 1.94 | 90% / 90% / 90% / 90% | 9.7% | 31% / 87% / 99% |
| Synthetic control | +0.10 | 1.49 | 91% / 91% / 91% / 91% | 8.7% | 38% / 95% / 100% |
| Augmented synthetic control | +0.11 | 1.42 | 90% / 90% / 90% / 90% | 8.8% | 42% / 96% / 100% |

Pass criteria (ASCM):
- (a) false-positive rate 8.8% (95% CI 6.8%-11.4%): PASS
- (b) coverage 90.3% / 90.3% / 90.3% / 90.3%: PASS
- (c) RMSE ratio vs DiD 0.73 (95% CI 0.69-0.78), vs naive 0.36 (0.33-0.39): FAIL
- (d) observed power at the planned MDE 79.1% (95% CI 73.8%-83.8%), median planned MDE 3.5%: PASS

Largest ASCM misses:

| Start | Regions | True | Estimate | 90% interval | Note |
|---|---|---|---|---|---|
| 2026-01-14 | 5 | 10% | 15.0% | 11.3% to 16.9% | interval missed truth |
| 2025-03-04 | 8 | 10% | 15.0% | 13.3% to 19.1% | interval missed truth, Ramadan/Eid |
| 2026-06-10 | 8 | 10% | 14.8% | 11.8% to 17.0% | interval missed truth, Ramadan/Eid |
| 2026-01-14 | 5 | 5% | 9.8% | 6.3% to 11.6% | interval missed truth |
| 2025-03-04 | 8 | 5% | 9.8% | 8.1% to 13.6% | interval missed truth, Ramadan/Eid |
| 2026-01-14 | 5 | 2% | 6.7% | 3.2% to 8.4% | interval missed truth |
| 2025-02-10 | 4 | 10% | 5.4% | 2.6% to 9.1% | interval missed truth |
| 2025-03-04 | 8 | 2% | 6.6% | 5.0% to 10.4% | interval missed truth, Ramadan/Eid |

## Synthetic Riyadh, treated groups drawn from the screen footprint (north districts)
Campaign length 14 days, 4-8 treated regions.

| Method | Bias (pp) | RMSE (pp) | Coverage 0/2/5/10% | False-pos. @0% | Power @2/5/10% |
|---|---|---|---|---|---|
| Naive pre/post | +0.59 | 4.27 | 88% / 88% / 88% / 88% | 8.2% | 12% / 27% / 70% |
| Difference-in-differences | +0.80 | 1.84 | 92% / 92% / 92% / 92% | 8.3% | 43% / 93% / 100% |
| Synthetic control | +0.39 | 1.51 | 91% / 91% / 91% / 91% | 8.7% | 46% / 97% / 100% |
| Augmented synthetic control | +0.27 | 1.52 | 90% / 90% / 90% / 90% | 9.3% | 48% / 95% / 100% |

Pass criteria (ASCM):
- (a) false-positive rate 9.3% (95% CI 7.3%-11.9%): PASS
- (b) coverage 89.7% / 89.7% / 89.7% / 89.7%: PASS
- (c) RMSE ratio vs DiD 0.83 (95% CI 0.79-0.87), vs naive 0.36 (0.33-0.38): FAIL
- (d) observed power at the planned MDE 69.4% (95% CI 65.0%-73.8%), median planned MDE 3.2%: FAIL

Largest ASCM misses:

| Start | Regions | True | Estimate | 90% interval | Note |
|---|---|---|---|---|---|
| 2026-06-08 | 6 | 10% | 15.9% | 13.1% to 18.4% | interval missed truth, Ramadan/Eid |
| 2026-06-08 | 6 | 5% | 10.6% | 7.9% to 13.0% | interval missed truth, Ramadan/Eid |
| 2026-06-08 | 6 | 2% | 7.5% | 4.9% to 9.8% | interval missed truth, Ramadan/Eid |
| 2026-06-08 | 6 | 0% | 5.4% | 2.8% to 7.7% | false positive, Ramadan/Eid |
| 2025-03-07 | 5 | 10% | 5.0% | 2.0% to 8.7% | interval missed truth, Ramadan/Eid |
| 2025-03-07 | 5 | 5% | 0.2% | -2.7% to 3.7% | interval missed truth, Ramadan/Eid |
| 2025-03-07 | 5 | 2% | -2.7% | -5.4% to 0.8% | interval missed truth, Ramadan/Eid |
| 2025-03-07 | 5 | 0% | -4.6% | -7.3% to -1.2% | false positive, Ramadan/Eid |

## Google Meridian simulated geos, weekly conversions (40 x 156 weeks)
Campaign length 4 weeks, 4-8 treated regions.

| Method | Bias (pp) | RMSE (pp) | Coverage 0/2/5/10% | False-pos. @0% | Power @2/5/10% |
|---|---|---|---|---|---|
| Naive pre/post | +0.55 | 10.74 | 90% / 90% / 90% / 90% | 7.2% | 9% / 12% / 20% |
| Difference-in-differences | +0.13 | 8.09 | 88% / 88% / 88% / 88% | 10.0% | 11% / 16% / 30% |
| Synthetic control | +0.21 | 8.14 | 88% / 88% / 88% / 88% | 11.0% | 12% / 17% / 32% |
| Augmented synthetic control | +0.40 | 8.09 | 86% / 86% / 86% / 86% | 9.5% | 11% / 19% / 36% |

Pass criteria (ASCM):
- (a) false-positive rate 9.5% (95% CI 7.4%-12.1%): PASS
- (b) coverage 86.2% / 86.2% / 86.2% / 86.2%: PASS
- (c) RMSE ratio vs DiD 1.00 (95% CI 0.97-1.03), vs naive 0.75 (0.70-0.81): FAIL
- (d) observed power at the planned MDE 80.3% (95% CI 76.6%-84.4%), median planned MDE 20.5%: PASS

Largest ASCM misses:

| Start | Regions | True | Estimate | 90% interval | Note |
|---|---|---|---|---|---|
| 2023-04-24 | 4 | 10% | -20.3% | -31.2% to -5.6% | interval missed truth |
| 2022-03-14 | 8 | 10% | 39.4% | 25.1% to 54.8% | interval missed truth |
| 2023-04-24 | 4 | 5% | -23.9% | -34.3% to -9.9% | interval missed truth |
| 2023-04-24 | 4 | 2% | -26.1% | -36.2% to -12.5% | interval missed truth |
| 2022-03-14 | 8 | 5% | 33.0% | 19.4% to 47.7% | interval missed truth |
| 2023-04-24 | 4 | 0% | -27.6% | -37.4% to -14.2% | false positive |
| 2022-03-14 | 8 | 2% | 29.2% | 16.0% to 43.5% | interval missed truth |
| 2022-03-14 | 8 | 0% | 26.7% | 13.8% to 40.7% | false positive |
