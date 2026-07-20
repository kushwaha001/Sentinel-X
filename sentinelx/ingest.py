"""Bring-Your-Own-Data ingest: turn external CSVs into a first-class plant.

This is the integration proof: Sentinel-X is not tied to its synthetic scenario
engine. Feed it real sensor history (SCADA/historian export, Tennessee Eastman,
your own plant) plus optional permit / work-order / ground-truth CSVs, and the
ENTIRE agent pipeline runs on it - fusion, verifier, RAG citations, permit
intelligence, compliance audit, orchestrator - and the plant appears in the
dashboard picker like any built-in template.

Usage:
    python -m sentinelx.ingest --make-sample
        writes example CSVs to output/sample_csv/ and prints the exact command

    python -m sentinelx.ingest READINGS.csv --name mysite --sensors SENSORS.csv
        [--zones ZONES.csv] [--permits PERMITS.csv] [--work-orders WOS.csv]
        [--scenarios SCENARIOS.csv] [--site "My Site"] [--sector "Oil & Gas"]

CSV formats (headers required):
    readings.csv   ts,sensor_id,value          (ts = epoch seconds OR minute index)
    sensors.csv    sensor_id,zone_id,kind,alarm_threshold,unit
    zones.csv      zone_id,name,hazard_class                       (optional)
    permits.csv    permit_id,kind,zone_id,valid_from,valid_to      (optional)
    work_orders.csv wo_id,zone_id,sensor_id,kind,detector_bypass,opened_at,closed_at (optional)
    scenarios.csv  scenario_id,pattern_id,zone_id,onset_ts,critical_ts,is_hazard,description (optional;
                   enables the judged FNR / lead-time metrics on YOUR data)
"""
import argparse
import json
import math
import re

import numpy as np
import pandas as pd

from . import db
from .scenario_engine import zone_polygon, T0
from .anomaly import load_readings, compute_signals, run_baseline
from .rag import RegulatoryRAG
from .fusion import FusionEngine
from .verifier import Verifier
from .metrics import evaluate, print_report
from .profiles import TEMPLATES

# synthesized plant geometry for ingested data (positions only affect display)
LON0, LAT0 = 78.000, 20.000
DX, DY = 0.004, 0.004
ZW, ZH = 0.0035, 0.0032


def _norm_ts(v):
    """Accept epoch seconds or minute-index timestamps."""
    v = float(v)
    return int(T0 + v * 60) if v < 10_000_000 else int(v)


def ingest(readings_csv, name, sensors_csv, zones_csv=None, permits_csv=None,
           wos_csv=None, scenarios_csv=None, site="", sector="ingested"):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise SystemExit("--name must be alphanumeric (it becomes the DB filename)")
    if name in TEMPLATES or name in ("steel", "default", "sentinelx"):
        raise SystemExit(f"--name '{name}' clashes with a built-in template; pick another")

    sensors = pd.read_csv(sensors_csv)
    readings = pd.read_csv(readings_csv)
    need = {"sensor_id", "zone_id", "kind", "alarm_threshold", "unit"}
    if not need.issubset(sensors.columns):
        raise SystemExit(f"sensors.csv must have columns {sorted(need)}")
    if not {"ts", "sensor_id", "value"}.issubset(readings.columns):
        raise SystemExit("readings.csv must have columns ts,sensor_id,value")

    # --- zones: from zones.csv or derived from sensors.csv ---
    if zones_csv:
        zdf = pd.read_csv(zones_csv)
        zones = [(r.zone_id, r.get("name", r.zone_id) if hasattr(r, "get") else r.name,
                  getattr(r, "hazard_class", "Hazardous - Zone 2"))
                 for r in zdf.itertuples()]
        zones = [(z[0], z[1] if isinstance(z[1], str) else z[0], z[2]) for z in zones]
    else:
        zones = [(z, z, "Hazardous - Zone 2") for z in sorted(sensors.zone_id.unique())]

    # --- lay zones on a grid (display only; adjacency emerges geometrically) ---
    cols = max(1, math.ceil(math.sqrt(len(zones))))
    pos = {}
    for i, (zid, _, _) in enumerate(zones):
        pos[zid] = (LON0 + (i % cols) * DX, LAT0 - (i // cols) * DY)

    con = db.connect(db.path_for(name))
    db.reset(con)
    for k, v in (("template", name), ("name", name.replace("_", " ").title()),
                 ("site", site or "external data"), ("sector", sector)):
        con.execute("INSERT INTO plant_meta VALUES (?,?)", (k, v))
    for zid, zname, hclass in zones:
        cx, cy = pos[zid]
        con.execute("INSERT INTO zones VALUES (?,?,?,?)",
                    (zid, zname, hclass, json.dumps(zone_polygon(cx, cy, ZW, ZH))))
    for r in sensors.itertuples():
        con.execute("INSERT INTO sensors VALUES (?,?,?,?,?,?)",
                    (r.sensor_id, r.zone_id, r.kind, float(r.alarm_threshold), r.unit, "active"))

    # synthesized workforce + musters (replace with real rosters when available)
    for i, (zid, zname, _) in enumerate(zones):
        con.execute("INSERT INTO workers VALUES (?,?,?,?,?)",
                    (f"IW-{2*i+1:02d}", f"Operator {zid}", f"{zname} Operator", zid, 1))
        con.execute("INSERT INTO workers VALUES (?,?,?,?,?)",
                    (f"IW-{2*i+2:02d}", f"Technician {zid}", "Field Technician", zid, 1))
    nonhaz = [z for z in zones if "non-hazard" in z[2].lower()] or zones[-1:]
    mz = nonhaz[0][0]
    mx, my = pos[mz]
    con.execute("INSERT INTO muster_points VALUES (?,?,?,?,?,?)",
                ("IMP-1", "Primary Assembly Point", mz, mx + DX * 0.9, my - DY * 0.9, 80))
    con.execute("INSERT INTO muster_points VALUES (?,?,?,?,?,?)",
                ("IMP-2", "North Gate Muster", zones[0][0], LON0 + DX * (cols - 1) / 2, LAT0 + DY * 0.8, 80))

    # --- readings (normalize timestamps) ---
    readings = readings[readings.sensor_id.isin(set(sensors.sensor_id))]
    rows = [( _norm_ts(r.ts), r.sensor_id, float(r.value)) for r in readings.itertuples()]
    con.executemany("INSERT INTO readings VALUES (?,?,?)", rows)

    if permits_csv:
        for r in pd.read_csv(permits_csv).itertuples():
            con.execute("INSERT INTO permits VALUES (?,?,?,?,?,?,?)",
                        (r.permit_id, r.kind, r.zone_id, _norm_ts(r.valid_from),
                         _norm_ts(r.valid_to), "active", "shift-in-charge"))
    if wos_csv:
        for r in pd.read_csv(wos_csv).itertuples():
            closed = None if pd.isna(r.closed_at) else _norm_ts(r.closed_at)
            con.execute("INSERT INTO work_orders VALUES (?,?,?,?,?,?,?,?)",
                        (r.wo_id, r.zone_id, None if pd.isna(r.sensor_id) else r.sensor_id,
                         r.kind, "open", int(r.detector_bypass), _norm_ts(r.opened_at), closed))
    if scenarios_csv:
        for r in pd.read_csv(scenarios_csv).itertuples():
            con.execute("INSERT INTO scenarios VALUES (?,?,?,?,?,?,?)",
                        (r.scenario_id, None if pd.isna(r.pattern_id) else r.pattern_id,
                         r.zone_id, _norm_ts(r.onset_ts), _norm_ts(r.critical_ts),
                         int(r.is_hazard), r.description))
    # routine changeovers so the handover pattern can participate
    tmin = min(r[0] for r in rows); tmax = max(r[0] for r in rows)
    for zid, *_ in zones:
        t = tmin + 6 * 3600
        while t < tmax:
            con.execute("INSERT INTO shift_changeovers VALUES (?,?)", (zid, int(t)))
            t += 8 * 3600
    con.commit()
    print(f"[ingest] '{name}': {len(zones)} zones, {len(sensors)} sensors, "
          f"{len(rows)} readings loaded.")

    # --- run the full agent pipeline on the ingested data ---
    sig = compute_signals(load_readings(con))
    run_baseline(sig, con)
    engine = FusionEngine(con, rag=RegulatoryRAG())
    engine.run(sig, verifier=Verifier())
    rep = evaluate(con)
    if rep["per_scenario"]:
        print_report(rep)
    else:
        n = con.execute("SELECT COUNT(*) FROM alerts WHERE engine='fusion'").fetchone()[0]
        print(f"[ingest] no ground-truth scenarios supplied - {n} compound alert(s) raised; "
              f"add scenarios.csv to compute FNR / lead-time metrics on your data.")
    db.metrics_path_for(name).write_text(json.dumps(rep, indent=2))
    print(f"[ingest] done. Open the dashboard and pick '{name}' from the plant menu "
          f"(or http://localhost:8000/?plant={name}).")


# ------------------------- sample data generator ------------------------- #
def make_sample():
    """Write a small realistic CSV set (gas compressor station) to output/sample_csv/."""
    out = db.OUT_DIR / "sample_csv"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    minutes = 1440
    t = np.arange(minutes)
    sensors = [
        ("GS-A", "K1", "gas", 50.0, "ppm HC", 8.0),
        ("TS-A", "K1", "temp", 95.0, "degC", 50.0),
        ("GS-B", "K2", "gas", 45.0, "%LEL", 6.0),
        ("PS-A", "K2", "pressure", 12.0, "bar", 6.0),
    ]
    series = {}
    for sid, z, kind, thr, unit, base in sensors:
        s = base + 0.04 * base * np.sin(2 * np.pi * t / 1440 + rng.uniform(0, 6.28)) \
            + np.convolve(rng.normal(0, 0.02 * base, minutes), np.ones(5) / 5, "same")
        series[sid] = s

    def ramp(sid, frac, a, b):
        thr = {s[0]: s[3] for s in sensors}[sid]
        base = {s[0]: s[5] for s in sensors}[sid]
        delta = frac * thr - base
        seg = np.linspace(0, 1, b - a) ** 1.3
        series[sid][a:b] += delta * seg
        he = min(b + 60, minutes); series[sid][b:he] += delta
        de = min(he + 120, minutes)
        if de > he:
            series[sid][he:de] += delta * np.linspace(1, 0, de - he)

    # KS1 (P-01 archetype): gas rising + hot work adjacent + detector bypassed
    ramp("GS-A", 0.65, 540, 750)
    # KS2 (P-05): two gas detectors co-trend across adjacent zones
    ramp("GS-A", 0.68, 240, 420); ramp("GS-B", 0.58, 240, 420)

    rows = [(m, sid, round(max(v[m], 0), 3)) for sid, v in series.items() for m in range(minutes)]
    pd.DataFrame(rows, columns=["ts", "sensor_id", "value"]).to_csv(out / "readings.csv", index=False)
    pd.DataFrame([s[:5] for s in sensors],
                 columns=["sensor_id", "zone_id", "kind", "alarm_threshold", "unit"]
                 ).to_csv(out / "sensors.csv", index=False)
    pd.DataFrame([("K1", "Compressor Hall", "Hazardous - Zone 1"),
                  ("K2", "Metering & Pig Launcher", "Hazardous - Zone 0"),
                  ("K3", "Control Room", "Non-hazardous")],
                 columns=["zone_id", "name", "hazard_class"]).to_csv(out / "zones.csv", index=False)
    pd.DataFrame([("PTW-9001", "hot_work", "K2", 480, 900)],
                 columns=["permit_id", "kind", "zone_id", "valid_from", "valid_to"]
                 ).to_csv(out / "permits.csv", index=False)
    pd.DataFrame([("WO-9001", "K2", "GS-B", "detector_maintenance", 1, 420, 870)],
                 columns=["wo_id", "zone_id", "sensor_id", "kind", "detector_bypass",
                          "opened_at", "closed_at"]).to_csv(out / "work_orders.csv", index=False)
    pd.DataFrame([
        ("KS1", "P-01", "K1", 540, 750, 1,
         "Hydrocarbon rising in compressor hall with hot work adjacent and metering detector bypassed."),
        ("KS2", "P-05", "K1", 240, 420, 1,
         "Compressor-hall and metering gas detectors co-trend below alarm."),
    ], columns=["scenario_id", "pattern_id", "zone_id", "onset_ts", "critical_ts",
                "is_hazard", "description"]).to_csv(out / "scenarios.csv", index=False)
    print(f"[ingest] sample CSVs written to {out}")
    print("Now run:\n"
          f"  python -m sentinelx.ingest {out / 'readings.csv'} --name compressor "
          f"--sensors {out / 'sensors.csv'} --zones {out / 'zones.csv'} "
          f"--permits {out / 'permits.csv'} --work-orders {out / 'work_orders.csv'} "
          f"--scenarios {out / 'scenarios.csv'} --site \"Hazira\" --sector \"Gas Transmission\"")


def make_tep():
    """Write a Tennessee-Eastman-style process dataset (offline, TEP-inspired:
    Reactor / Separator / Stripper unit structure, correlated multi-variable
    channels, an IDV-style fault ramp) and ingest it as plant 'tep'."""
    out = db.OUT_DIR / "tep_csv"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(11)
    minutes = 1440
    t = np.arange(minutes)
    sensors = [
        ("TEP-G1",  "R", "gas",      50.0, "ppm A-feed", 8.0),
        ("TEP-P7",  "R", "pressure", 2900.0, "kPa",   2705.0),
        ("TEP-T9",  "R", "temp",     150.0, "degC",    120.4),
        ("TEP-F6",  "R", "flow",     500.0, "kscmh",   322.0),
        ("TEP-P13", "S", "pressure", 3100.0, "kPa",   2634.0),
        ("TEP-T11", "S", "temp",     110.0, "degC",     81.0),
        ("TEP-T18", "P", "temp",      95.0, "degC",     65.7),
        ("TEP-G23", "P", "gas",       45.0, "% conc",    6.0),
    ]
    series = {}
    for sid, z, kind, thr, unit, base in sensors:
        s = base + 0.03 * base * np.sin(2 * np.pi * t / 1440 + rng.uniform(0, 6.28)) \
            + 0.012 * base * np.sin(2 * np.pi * t / 97 + rng.uniform(0, 6.28)) \
            + np.convolve(rng.normal(0, 0.015 * base, minutes), np.ones(7) / 7, "same")
        series[sid] = s

    def ramp(sid, frac, a, b):
        thr = {s[0]: s[3] for s in sensors}[sid]; base = {s[0]: s[5] for s in sensors}[sid]
        delta = frac * thr - base
        seg = np.linspace(0, 1, b - a) ** 1.3
        series[sid][a:b] += delta * seg
        he = min(b + 60, minutes); series[sid][b:he] += delta
        de = min(he + 120, minutes)
        if de > he: series[sid][he:de] += delta * np.linspace(1, 0, de - he)

    # IDV(1)-style upset: reactor pressure/temp drift as background of the fault
    series["TEP-P7"][540:900] += np.linspace(0, 90, 360)
    series["TEP-T9"][540:900] += np.linspace(0, 9, 360)
    ramp("TEP-G1", 0.66, 540, 750)                       # compound case (P-01)
    ramp("TEP-G1", 0.68, 240, 420); ramp("TEP-G23", 0.58, 240, 420)   # co-trend (P-05)

    rows = [(m, sid, round(max(v[m], 0), 3)) for sid, v in series.items() for m in range(minutes)]
    pd.DataFrame(rows, columns=["ts", "sensor_id", "value"]).to_csv(out / "readings.csv", index=False)
    pd.DataFrame([s[:5] for s in sensors],
                 columns=["sensor_id", "zone_id", "kind", "alarm_threshold", "unit"]).to_csv(out / "sensors.csv", index=False)
    pd.DataFrame([("R", "Reactor Section", "Hazardous - Zone 1"),
                  ("S", "Separator", "Hazardous - Zone 1"),
                  ("P", "Stripper & Recycle", "Hazardous - Zone 2"),
                  ("C", "Control Building", "Non-hazardous")],
                 columns=["zone_id", "name", "hazard_class"]).to_csv(out / "zones.csv", index=False)
    pd.DataFrame([("PTW-TEP1", "hot_work", "S", 480, 900)],
                 columns=["permit_id", "kind", "zone_id", "valid_from", "valid_to"]).to_csv(out / "permits.csv", index=False)
    pd.DataFrame([("WO-TEP1", "P", "TEP-G23", "detector_maintenance", 1, 420, 870)],
                 columns=["wo_id", "zone_id", "sensor_id", "kind", "detector_bypass",
                          "opened_at", "closed_at"]).to_csv(out / "work_orders.csv", index=False)
    pd.DataFrame([
        ("TS1", "P-01", "R", 540, 750, 1,
         "TEP fault replay: A-feed composition rising in the reactor during hot work at the separator with a stripper detector bypassed."),
        ("TS2", "P-05", "R", 240, 420, 1,
         "Reactor and stripper composition channels co-trend below alarm."),
    ], columns=["scenario_id", "pattern_id", "zone_id", "onset_ts", "critical_ts",
                "is_hazard", "description"]).to_csv(out / "scenarios.csv", index=False)
    ingest(str(out / "readings.csv"), "tep", str(out / "sensors.csv"),
           zones_csv=str(out / "zones.csv"), permits_csv=str(out / "permits.csv"),
           wos_csv=str(out / "work_orders.csv"), scenarios_csv=str(out / "scenarios.csv"),
           site="Eastman archetype", sector="Continuous Process (TEP-style)")


def main():
    ap = argparse.ArgumentParser(description="Sentinel-X BYO-data CSV ingest")
    ap.add_argument("readings", nargs="?", help="readings.csv (ts,sensor_id,value)")
    ap.add_argument("--name", help="plant key (becomes output/<name>.db)")
    ap.add_argument("--sensors", help="sensors.csv")
    ap.add_argument("--zones", help="zones.csv (optional)")
    ap.add_argument("--permits", help="permits.csv (optional)")
    ap.add_argument("--work-orders", dest="wos", help="work_orders.csv (optional)")
    ap.add_argument("--scenarios", help="scenarios.csv ground truth (optional)")
    ap.add_argument("--site", default="", help="display site name")
    ap.add_argument("--sector", default="ingested", help="display sector")
    ap.add_argument("--make-sample", action="store_true",
                    help="write example CSVs to output/sample_csv/ and exit")
    ap.add_argument("--make-tep", action="store_true",
                    help="generate + ingest the TEP-style continuous-process demo plant")
    args = ap.parse_args()
    if args.make_sample:
        make_sample(); return
    if args.make_tep:
        make_tep(); return
    if not (args.readings and args.name and args.sensors):
        ap.error("readings.csv, --name and --sensors are required (or use --make-sample)")
    ingest(args.readings, args.name, args.sensors, zones_csv=args.zones,
           permits_csv=args.permits, wos_csv=args.wos, scenarios_csv=args.scenarios,
           site=args.site, sector=args.sector)


if __name__ == "__main__":
    main()
