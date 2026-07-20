"""Real-data feeder: turn a real sensor CSV into a Sentinel-X plant and/or a live stream.

Works out of the box with SKAB (Skoltech Anomaly Benchmark: real water-circulation
testbed with labelled anomalies, https://github.com/waico/SKAB) and any generic
ts,sensor_id,value CSV. Uses stdlib only.

  python push_feed.py ingest realdata\\skab_valve1_0.csv --name skab
      convert + register as a plant (zones, thresholds from normal data,
      labelled anomaly blocks become ground-truth scenarios), run all agents

  python push_feed.py stream realdata\\skab_valve1_0.csv --rate 8
      POST each sample to the running server's /api/live/push, exactly like a
      real SCADA/MQTT bridge would (watch it arrive tagged EXT on the Live Twin)
"""
import argparse
import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

SKAB_CHANNELS = {   # column -> (sensor_id, zone, kind, unit)
    "Accelerometer1RMS": ("VIB-1", "P1", "flow", "g RMS"),
    "Accelerometer2RMS": ("VIB-2", "P1", "flow", "g RMS"),
    "Current":           ("CUR-1", "P1", "flow", "A"),
    "Voltage":           ("VLT-1", "P1", "flow", "V"),
    "Pressure":          ("PRS-1", "H1", "pressure", "bar"),
    "Volume Flow RateRMS": ("FLW-1", "H1", "flow", "m3/h"),
    "Temperature":       ("TMP-1", "T1", "temp", "degC"),
    "Thermocouple":      ("TMP-2", "T1", "temp", "degC"),
}
SKAB_ZONES = [("P1", "Pump & Motor", "Hazardous - Zone 2"),
              ("H1", "Hydraulic Loop", "Hazardous - Zone 2"),
              ("T1", "Thermal Circuit", "Non-hazardous")]


def read_skab(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8"), delimiter=";"))
    if not rows or "anomaly" not in rows[0]:
        sys.exit("not a SKAB file (expected ';' delimiter with an 'anomaly' column)")
    return rows


def cmd_ingest(args):
    import pandas as pd
    sys.path.insert(0, str(Path(__file__).parent))
    from sentinelx.ingest import ingest
    rows = read_skab(args.csv)
    out = Path("output/skab_csv"); out.mkdir(parents=True, exist_ok=True)
    readings, per = [], {}
    for i, r in enumerate(rows):
        for col, (sid, z, kind, unit) in SKAB_CHANNELS.items():
            v = float(r[col]); readings.append((i, sid, v))
            per.setdefault(sid, {"n": [], "a": []})["a" if float(r["anomaly"]) else "n"].append(v)
    pd.DataFrame(readings, columns=["ts", "sensor_id", "value"]).to_csv(out / "readings.csv", index=False)
    sensors = [(sid, z, kind, round(max(per[sid]["n"]) * 1.03, 5), unit)
               for col, (sid, z, kind, unit) in SKAB_CHANNELS.items()]
    pd.DataFrame(sensors, columns=["sensor_id", "zone_id", "kind", "alarm_threshold", "unit"]
                 ).to_csv(out / "sensors.csv", index=False)
    pd.DataFrame(SKAB_ZONES, columns=["zone_id", "name", "hazard_class"]).to_csv(out / "zones.csv", index=False)
    blocks, s = [], None
    for i, r in enumerate(rows):
        if float(r["anomaly"]) and s is None: s = i
        if not float(r["anomaly"]) and s is not None: blocks.append((s, i)); s = None
    if s is not None: blocks.append((s, len(rows) - 1))
    scen = [(f"SK{j+1}", "", "P1", a, b, 1, f"SKAB labelled anomaly block {j+1} (real testbed data)")
            for j, (a, b) in enumerate(blocks[:5])]
    pd.DataFrame(scen, columns=["scenario_id", "pattern_id", "zone_id", "onset_ts",
                                "critical_ts", "is_hazard", "description"]).to_csv(out / "scenarios.csv", index=False)
    ingest(str(out / "readings.csv"), args.name, str(out / "sensors.csv"),
           zones_csv=str(out / "zones.csv"), scenarios_csv=str(out / "scenarios.csv"),
           site="SKAB testbed (real data)", sector="Rotating Equipment")
    print(f"[push_feed] real SKAB data registered as plant '{args.name}' "
          f"({len(rows)} samples, {len(blocks)} labelled anomaly blocks).")


def cmd_stream(args):
    p = Path(args.csv)
    rows = read_skab(p) if ";" in p.open(encoding="utf-8").readline() else \
        [dict(zip(["ts", "sensor_id", "value"], r)) for r in csv.reader(p.open(encoding="utf-8"))][1:]
    url = args.server.rstrip("/") + "/api/live/push"
    sent = 0
    print(f"[push_feed] streaming {p.name} -> {url} at {args.rate} samples/s (Ctrl+C stops)")
    for i, r in enumerate(rows):
        if "anomaly" in r:      # SKAB: fan one row out to all channels
            for col, (sid, *_rest) in SKAB_CHANNELS.items():
                _post(url, {"sensor_id": sid, "value": float(r[col]), "ts": i})
                sent += 1
        else:
            _post(url, {"sensor_id": r["sensor_id"], "value": float(r["value"]),
                        "ts": float(r["ts"])}); sent += 1
        if args.limit and i + 1 >= args.limit: break
        time.sleep(1.0 / max(args.rate, 0.1))
    print(f"[push_feed] done: {sent} readings pushed.")


def _post(url, payload):
    req = urllib.request.Request(url, json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=5).read()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ingest"); a.add_argument("csv"); a.add_argument("--name", default="skab")
    b = sub.add_parser("stream"); b.add_argument("csv")
    b.add_argument("--rate", type=float, default=8); b.add_argument("--limit", type=int, default=0)
    b.add_argument("--server", default="http://localhost:8000")
    args = ap.parse_args()
    cmd_ingest(args) if args.cmd == "ingest" else cmd_stream(args)
