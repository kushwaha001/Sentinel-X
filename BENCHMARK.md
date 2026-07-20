# Benchmarking Sentinel-X

Two levels: the built-in reproducible benchmark (run it right now), and the real
Tennessee Eastman Process benchmark (requires a one-time dataset download).

--------------------------------------------------------------------------------
## 1. Built-in benchmark (works offline, one command)

```
python run_demo.py                      # build all plants (if not already built)
python -m sentinelx.ingest --make-tep   # add the TEP-style plant
python -m sentinelx.benchmark
```

Output: a markdown table (also saved to `output/benchmark_report.md`) covering
every built plant. Current verified result:

- 22/22 hazardous scenarios detected, 0.0% FNR across 6 plants
- 0 false positives in 144 plant-hours
- median lead time 50 to 70 minutes vs 9 to 10 for the single-sensor baseline
- baseline FNR on the same streams: 66.7 to 100%

Definitions (also printed in the report):
- FNR and lead time come from labelled ground truth: every injected scenario has
  a known onset and critical timestamp (metrics.py computes T-minus).
- A false positive is any HIGH/CRITICAL fusion alert that falls outside every
  incident-affected period (onset-30 min to critical+180 min, same or adjacent
  zone). The +180 covers the physical hold and decay of the injected ramps.
- Verifier downgrades are alerts suppressed WITH cited calibration evidence
  (the false-positive control mechanism, demonstrated by the benign scenarios).
- Seeds are fixed, so anyone can rerun and get identical numbers. That
  reproducibility IS the credibility claim.

--------------------------------------------------------------------------------
## 2. Real Tennessee Eastman Process benchmark

TEP is the classic chemical-process fault-detection benchmark: a simulated
reactor/separator/stripper plant with 20 disturbance types (IDV 1-20) and
labelled fault start times. Getting it:

- Kaggle: search "tennessee eastman process simulation dataset"
  (the rieth et al. upload; also mirrored as CSV conversions such as
  `afrniomelo/tep-csv`).
- Harvard Dataverse: DOI 10.7910/DVN/6C3JR1 (original .RData files; convert
  with the `pyreadr` package, or use a Kaggle CSV mirror to stay dependency-free).

### 2.1 Convert to Sentinel-X CSVs

TEP fault runs are 960 samples at 3-minute intervals (48 h); faults start at
sample 160 (minute 480). Reshape one run to long form:

```python
import pandas as pd
df = pd.read_csv("tep_faulty_run.csv")          # columns: xmeas_1..41, xmv_1..11
keep = [f"xmeas_{i}" for i in (1,2,3,7,9,11,13,18,21)]   # pick channels you care about
long = df[keep].reset_index().melt("index", var_name="sensor_id", value_name="value")
long["ts"] = long["index"] * 3                  # minute index (3-min samples)
long[["ts","sensor_id","value"]].to_csv("readings.csv", index=False)
```

sensors.csv: map each channel to a zone/kind and set the alarm threshold from a
NORMAL (fault-free) run, e.g. `alarm_threshold = normal_run[ch].quantile(0.995) * 1.1`:

```
sensor_id,zone_id,kind,alarm_threshold,unit
xmeas_7,R,pressure,2830,kPa
xmeas_9,R,temp,122.5,degC
...
```

scenarios.csv: the ground truth that makes FNR/lead-time computable. Fault
start = onset; pick your response horizon as critical (e.g. +90 min):

```
scenario_id,pattern_id,zone_id,onset_ts,critical_ts,is_hazard,description
IDV1,P-05,R,480,570,1,IDV(1) A/C feed ratio step fault
```

### 2.2 Ingest and score

```
python -m sentinelx.ingest readings.csv --name tep-real --sensors sensors.csv \
  --zones zones.csv --scenarios scenarios.csv --site "TEP benchmark" --sector "Chemical"
python -m sentinelx.benchmark
```

Your run appears as a row in the benchmark table with its own FNR, lead time
and false-positive count; the dashboard picks it up in the plant menu too.

### 2.3 Interpreting results honestly

- Sentinel-X detects COMPOUND risk. Pure process faults with no operational
  context (no permits/work orders) exercise mainly the P-05 co-trend pattern
  and the anomaly layer; expect it to catch drift-type faults early and to be
  silent on faults that never move two channels. Add permit/work-order CSVs to
  reproduce compound conditions (the bundled `--make-tep` plant shows the shape).
- Compare against the same single-sensor baseline the harness prints; that
  contrast (fusion vs threshold) is the claim, not absolute fault coverage.
- Report lead time relative to YOUR chosen critical horizon and say so.

--------------------------------------------------------------------------------
## 3. Benchmarking your own plant data

Identical flow: readings.csv + sensors.csv (+ scenarios.csv if you have labelled
incidents or near-misses) -> `python -m sentinelx.ingest` -> `python -m
sentinelx.benchmark`. Without scenarios.csv you still get alerts and the live
twin, but FNR/lead-time need labels: use logged incident times from your HSE
register as ground truth.
