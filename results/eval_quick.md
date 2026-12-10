# Monte Carlo evaluation (quick)

60 simulated campaigns per panel, lifts 0%, 2%, 5%, 10% injected into random treated groups; 39 size-matched placebo groups per campaign; alpha 0.1. Runtime 184.2 s.

## Synthetic Riyadh districts, daily orders (30 x 730 days)
Campaign length 14 days, 4-8 treated regions.

| Method | Bias (pp) | RMSE (pp) | Coverage 0/2/5/10% | False-pos. @0% | Power @2/5/10% |
|---|---|---|---|---|---|
| Naive pre/post | +0.99 | 3.74 | 92% / 92% / 92% / 92% | 3.3% | 13% / 37% / 78% |
| Difference-in-differences | +0.19 | 2.13 | 85% / 85% / 85% / 85% | 15.0% | 35% / 82% / 98% |
| Synthetic control | +0.06 | 1.74 | 82% / 82% / 82% / 82% | 13.3% | 35% / 90% / 100% |
| Augmented synthetic control | +0.04 | 1.63 | 82% / 82% / 82% / 82% | 15.0% | 40% / 92% / 100% |

Pass criteria (ASCM):
- (a) false-positive rate 15.0% (95% CI 8.1%-26.1%): FAIL
- (b) coverage 81.7% / 81.7% / 81.7% / 81.7%: FAIL
- (c) RMSE ratio vs DiD 0.77 (95% CI 0.64-0.90), vs naive 0.44 (0.34-0.56): FAIL
- (d) observed power at the planned MDE 75.0% (95% CI 69.4%-80.6%), median planned MDE 3.5%: PASS

Largest ASCM misses:

| Start | Regions | True | Estimate | 90% interval | Note |
|---|---|---|---|---|---|
| 2025-01-23 | 6 | 10% | 5.6% | 2.7% to 8.0% | interval missed truth |
| 2025-01-23 | 6 | 5% | 0.8% | -2.0% to 3.1% | interval missed truth |
| 2025-01-03 | 5 | 10% | 14.1% | 12.5% to 16.7% | interval missed truth |
| 2025-01-23 | 6 | 2% | -2.1% | -4.8% to 0.1% | interval missed truth |
| 2025-01-23 | 6 | 0% | -4.0% | -6.7% to -1.8% | false positive |
| 2025-01-03 | 5 | 5% | 8.9% | 7.4% to 11.4% | interval missed truth |
| 2025-01-03 | 5 | 2% | 5.8% | 4.4% to 8.2% | interval missed truth |
| 2025-01-03 | 5 | 0% | 3.8% | 2.3% to 6.1% | false positive |

## Synthetic Riyadh, treated groups drawn from the screen footprint (north districts)
Campaign length 14 days, 4-8 treated regions.

| Method | Bias (pp) | RMSE (pp) | Coverage 0/2/5/10% | False-pos. @0% | Power @2/5/10% |
|---|---|---|---|---|---|
| Naive pre/post | +1.00 | 4.45 | 92% / 92% / 92% / 92% | 6.7% | 12% / 32% / 72% |
| Difference-in-differences | +0.39 | 1.86 | 92% / 92% / 92% / 92% | 5.0% | 30% / 85% / 100% |
| Synthetic control | -0.06 | 1.55 | 90% / 90% / 90% / 90% | 6.7% | 28% / 90% / 100% |
| Augmented synthetic control | -0.18 | 1.55 | 83% / 83% / 83% / 83% | 11.7% | 32% / 88% / 100% |

Pass criteria (ASCM):
- (a) false-positive rate 11.7% (95% CI 5.8%-22.2%): FAIL
- (b) coverage 83.3% / 83.3% / 83.3% / 83.3%: FAIL
- (c) RMSE ratio vs DiD 0.83 (95% CI 0.72-0.98), vs naive 0.35 (0.28-0.44): FAIL
- (d) observed power at the planned MDE 86.1% (95% CI 77.8%-94.4%), median planned MDE 2.8%: PASS

Largest ASCM misses:

| Start | Regions | True | Estimate | 90% interval | Note |
|---|---|---|---|---|---|
| 2025-08-03 | 7 | 10% | 14.0% | 11.2% to 16.0% | interval missed truth |
| 2025-08-03 | 7 | 5% | 8.8% | 6.2% to 10.8% | interval missed truth |
| 2025-08-03 | 7 | 2% | 5.7% | 3.1% to 7.6% | interval missed truth |
| 2025-08-03 | 7 | 0% | 3.6% | 1.1% to 5.5% | false positive |
| 2026-03-07 | 5 | 10% | 13.4% | 10.6% to 16.8% | interval missed truth, Ramadan/Eid |
| 2025-11-13 | 4 | 10% | 6.7% | 3.9% to 9.2% | interval missed truth |
| 2026-03-07 | 5 | 5% | 8.2% | 5.5% to 11.5% | interval missed truth, Ramadan/Eid |
| 2025-11-13 | 4 | 5% | 1.8% | -0.9% to 4.2% | interval missed truth |

## Google Meridian simulated geos, weekly conversions (40 x 156 weeks)
Campaign length 4 weeks, 4-8 treated regions.

| Method | Bias (pp) | RMSE (pp) | Coverage 0/2/5/10% | False-pos. @0% | Power @2/5/10% |
|---|---|---|---|---|---|
| Naive pre/post | +2.48 | 10.47 | 87% / 87% / 87% / 87% | 6.7% | 8% / 12% / 20% |
| Difference-in-differences | +1.20 | 6.82 | 90% / 90% / 90% / 90% | 1.7% | 7% / 13% / 35% |
| Synthetic control | +1.47 | 6.74 | 90% / 90% / 90% / 90% | 1.7% | 7% / 12% / 35% |
| Augmented synthetic control | +1.90 | 7.54 | 88% / 88% / 88% / 88% | 5.0% | 10% / 17% / 42% |

Pass criteria (ASCM):
- (a) false-positive rate 5.0% (95% CI 1.7%-13.7%): PASS
- (b) coverage 88.3% / 88.3% / 88.3% / 88.3%: PASS
- (c) RMSE ratio vs DiD 1.11 (95% CI 0.98-1.23), vs naive 0.72 (0.59-0.89): FAIL
- (d) observed power at the planned MDE 75.0% (95% CI 61.1%-88.9%), median planned MDE 29.5%: PASS

Largest ASCM misses:

| Start | Regions | True | Estimate | 90% interval | Note |
|---|---|---|---|---|---|
| 2022-10-31 | 5 | 10% | 35.5% | 15.8% to 64.6% | interval missed truth |
| 2022-10-31 | 5 | 5% | 29.3% | 10.5% to 57.1% | interval missed truth |
| 2022-10-31 | 5 | 2% | 25.6% | 7.4% to 52.6% | interval missed truth |
| 2022-10-31 | 5 | 0% | 23.2% | 5.3% to 49.6% | false positive |
| 2022-06-06 | 4 | 10% | 31.2% | 17.6% to 60.5% | interval missed truth |
| 2022-06-06 | 4 | 5% | 25.2% | 12.3% to 53.2% | interval missed truth |
| 2022-06-06 | 4 | 2% | 21.6% | 9.1% to 48.9% | interval missed truth |
| 2022-06-06 | 4 | 0% | 19.2% | 6.9% to 45.9% | false positive |
