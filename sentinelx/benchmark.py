"""Benchmark harness: one command, every judged number, for every built plant.

    python -m sentinelx.benchmark

Per plant it reports:
  detection rate / FNR (fusion vs single-sensor baseline)   from labelled ground truth
  median lead time                                          minutes of early warning
  false positives                                           strong (HIGH/CRITICAL) alerts
                                                            outside every incident-affected
                                                            period (onset-30m .. critical+180m,
                                                            same or adjacent zone)
  verifier downgrades                                       FP control with cited evidence

Writes a markdown report to output/benchmark_report.md so results can be shown
as-is. See BENCHMARK.md for running this against the real Tennessee Eastman
benchmark or your own data.
"""
import json

from . import db
from .fusion import zone_adjacency

PRE_MIN = 30           # minutes before onset still attributable to the scenario
POST_MIN = 180         # ramp hold (60) + decay (120) after critical


def bench_plant(key):
    path = db.path_for(key)
    mfile = db.metrics_path_for(key)
    if not path.exists() or not mfile.exists():
        return None
    rep = json.loads(mfile.read_text())
    s = rep.get("summary", {})
    if "fusion" not in s:
        return None
    con = db.connect(path)
    meta = {r["key"]: r["value"] for r in con.execute("SELECT key,value FROM plant_meta")}
    adj = zone_adjacency(con)
    scen = db.rows_to_dicts(con.execute("SELECT * FROM scenarios").fetchall())
    alerts = db.rows_to_dicts(
        con.execute("SELECT * FROM alerts WHERE engine='fusion'").fetchall())

    windows = []
    for sc in scen:                       # every labelled scenario (incl. benign)
        zones = {sc["zone_id"]} | adj.get(sc["zone_id"], set())
        windows.append((sc["onset_ts"] - PRE_MIN * 60,
                        sc["critical_ts"] + POST_MIN * 60, zones))
    strong = [a for a in alerts if a["severity"] != "ADVISORY"]
    fp = [a for a in strong
          if not any(w[0] <= a["ts"] <= w[1] and a["zone_id"] in w[2] for w in windows)]
    downs = len([a for a in alerts if isinstance(a.get("verifier"), dict)
                 and a["verifier"].get("verdict") == "DOWNGRADED"])
    f, b = s["fusion"], s["baseline"]
    return {"plant": key, "name": meta.get("name", key),
            "scenarios": f["scenarios"], "detected": f["detected"],
            "fnr": f["FNR_pct"], "base_fnr": b["FNR_pct"],
            "lead": f["median_lead_time_min"], "base_lead": b["median_lead_time_min"],
            "strong": len(strong), "fp": len(fp), "downgrades": downs}


def main():
    keys = []
    for fdb in sorted(db.OUT_DIR.glob("*.db")):
        keys.append("steel" if fdb.name == "sentinelx.db" else fdb.stem)
    rows = [r for r in (bench_plant(k) for k in keys) if r]
    if not rows:
        raise SystemExit("no built plants found; run: python run_demo.py")

    hdr = ("| Plant | Scenarios | Fusion detected | Fusion FNR | Baseline FNR | "
           "Median lead (min) | False positives / 24h | Verifier downgrades |")
    sep = "|" + "---|" * 8
    lines = [hdr, sep]
    for r in rows:
        lines.append(f"| {r['name']} ({r['plant']}) | {r['scenarios']} | "
                     f"{r['detected']}/{r['scenarios']} | {r['fnr']}% | {r['base_fnr']}% | "
                     f"{r['lead']} | {r['fp']} | {r['downgrades']} |")
    agg_n = sum(r["scenarios"] for r in rows)
    agg_d = sum(r["detected"] for r in rows)
    agg_fp = sum(r["fp"] for r in rows)
    table = "\n".join(lines)
    summary = (f"\n**Aggregate: {agg_d}/{agg_n} hazardous scenarios detected "
               f"({round(100*(1-agg_d/max(agg_n,1)),1)}% FNR) across {len(rows)} plants, "
               f"{agg_fp} false positives in {len(rows)*24}h of operation.**\n\n"
               "Method: FNR / lead time computed against labelled ground-truth onset and "
               "critical timestamps (metrics.py). A false positive is a HIGH/CRITICAL "
               f"fusion alert outside every incident-affected period (onset-{PRE_MIN}m to "
               f"critical+{POST_MIN}m, same or adjacent zone). Deterministic seeds: rerun "
               "reproduces identical numbers.")
    report = "# Sentinel-X Benchmark Report\n\n" + table + "\n" + summary + "\n"
    out = db.OUT_DIR / "benchmark_report.md"
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"saved -> {out}")


if __name__ == "__main__":
    main()
