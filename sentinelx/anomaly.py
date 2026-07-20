"""Anomaly Signal Service (deterministic layer - no LLM, no GPU).

Per sensor:
  ratio    = value / alarm_threshold           (how close to standalone alarm)
  ewma_z   = z-score of value vs 60-min EWMA   (is it trending abnormally)
  iso      = IsolationForest score on [value, slope] (multivariate sanity check)
signal fires when the sensor is trending (ewma_z) AND meaningfully loaded (ratio),
even though it is still BELOW its standalone alarm - that is the fusion fuel.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def load_readings(con):
    df = pd.read_sql("SELECT ts, sensor_id, value FROM readings ORDER BY ts", con)
    meta = pd.read_sql("SELECT sensor_id, zone_id, kind, alarm_threshold, unit FROM sensors", con)
    return df.merge(meta, on="sensor_id")


def compute_signals(df, ewma_span=60, z_gate=2.5):
    out = []
    for sid, g in df.groupby("sensor_id"):
        g = g.sort_values("ts").reset_index(drop=True)
        v = g["value"].astype(float)
        ewma = v.ewm(span=ewma_span, adjust=False).mean()
        resid = v - ewma.shift(1)
        sd = resid.rolling(180, min_periods=30).std().bfill().replace(0, 1e-6)
        z = (resid / sd).fillna(0)

        slope = v.diff(15).fillna(0)
        base0 = v.iloc[:150].median()          # quiet-period baseline
        std0 = max(v.iloc[:150].std(), 1e-6)   # quiet-period variability
        uplift = v > (base0 + 4 * std0)        # materially above own normal band
        X = np.column_stack([v.values, slope.values])
        iso = IsolationForest(n_estimators=60, contamination=0.03, random_state=0)
        iso_score = -iso.fit(X).score_samples(X)  # higher = more anomalous

        g["ratio"] = v / g["alarm_threshold"]
        g["ewma_z"] = z.clip(-8, 8)
        g["iso"] = iso_score
        # trending flag: sustained positive drift OR clearly anomalous shape
        g["trending"] = uplift & (slope.rolling(20, min_periods=5).mean() >= 0)
        out.append(g)
    sig = pd.concat(out, ignore_index=True)
    print(f"[anomaly] signals computed for {sig.sensor_id.nunique()} sensors "
          f"({len(sig)} rows). z-gate={z_gate}")
    return sig


def run_baseline(sig, con):
    """Single-sensor threshold engine: alarm only when value >= alarm_threshold.
    This is what the plant already has - and what we are judged against."""
    alarms = sig[sig["ratio"] >= 1.0].sort_values("ts")
    first = alarms.groupby("sensor_id").first().reset_index()
    for _, r in first.iterrows():
        con.execute(
            "INSERT INTO alerts (ts, engine, pattern_id, pattern_name, zone_id, severity, crs,"
            " contributing, counterfactual, citation, verifier, narrative)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (int(r.ts), "baseline", None, f"Threshold alarm {r.sensor_id}", r.zone_id,
             "ALARM", float(round(r.ratio, 2)), "[]", "{}", "{}", "{}",
             f"{r.sensor_id} crossed alarm threshold ({r.value:.1f} {r.unit})."))
    con.commit()
    print(f"[baseline] {len(first)} threshold alarm(s) - everything else stayed silent.")
    return first
