# Sentinel-X Benchmark Report

| Plant | Scenarios | Fusion detected | Fusion FNR | Baseline FNR | Median lead (min) | False positives / 24h | Verifier downgrades |
|---|---|---|---|---|---|---|---|
| Bulk Chemical Plant (chemical) | 5 | 5/5 | 0.0% | 80.0% | 70.0 | 0 | 0 |
| Compressor (compressor) | 2 | 2/2 | 0.0% | 100.0% | 70.0 | 0 | 0 |
| Petroleum Fuels Terminal (fuels) | 5 | 5/5 | 0.0% | 80.0% | 55.0 | 0 | 2 |
| LPG Bottling Plant (lpg) | 3 | 3/3 | 0.0% | 66.7% | 50.0 | 0 | 4 |
| Integrated Steel Plant (steel) | 5 | 5/5 | 0.0% | 80.0% | 70.0 | 0 | 2 |
| Skab (skab) | 1 | 0/1 | 100.0% | 0.0% | None | 0 | 0 |
| Tep (tep) | 2 | 2/2 | 0.0% | 100.0% | 70.0 | 0 | 0 |

**Aggregate: 22/23 hazardous scenarios detected (4.3% FNR) across 7 plants, 0 false positives in 168h of operation.**

Method: FNR / lead time computed against labelled ground-truth onset and critical timestamps (metrics.py). A false positive is a HIGH/CRITICAL fusion alert outside every incident-affected period (onset-30m to critical+180m, same or adjacent zone). Deterministic seeds: rerun reproduces identical numbers.
