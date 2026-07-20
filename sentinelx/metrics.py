"""Metrics harness - regenerates every judged number from raw data.

For each labelled hazardous scenario (known onset/critical timestamps):
  detected(engine)  : first alert of that engine in the scenario zone (or adjacent
                      anchor for fusion) within [onset, critical + grace]
  lead_time_min     : critical_ts - first_detection_ts  (positive = early warning)
  FNR               : missed hazardous scenarios / total hazardous scenarios
Reproducible evaluation: run `python -m sentinelx.metrics` any time.
"""
import json

from . import db

GRACE_MIN = 20


def evaluate(con):
    scenarios = db.rows_to_dicts(
        con.execute("SELECT * FROM scenarios ORDER BY onset_ts").fetchall())
    alerts = db.rows_to_dicts(con.execute("SELECT * FROM alerts ORDER BY ts").fetchall())
    adj_rows = con.execute("SELECT zone_id, geojson FROM zones").fetchall()
    from .fusion import zone_adjacency
    adj = zone_adjacency(con)
    _ = adj_rows

    results, per_engine = [], {"fusion": [], "baseline": []}
    for sc in scenarios:
        if not sc["is_hazard"]:
            continue
        window = (sc["onset_ts"], sc["critical_ts"] + GRACE_MIN * 60)
        zones_ok = {sc["zone_id"]} | adj[sc["zone_id"]]
        row = {"scenario": sc["scenario_id"], "pattern": sc["pattern_id"],
               "zone": sc["zone_id"], "description": sc["description"]}
        for eng in ("fusion", "baseline"):
            hits = [a for a in alerts if a["engine"] == eng
                    and window[0] <= a["ts"] <= window[1]
                    and a["zone_id"] in zones_ok
                    and (eng == "baseline" or a["severity"] != "ADVISORY")]
            if hits:
                first = min(hits, key=lambda a: a["ts"])
                lead = round((sc["critical_ts"] - first["ts"]) / 60.0, 1)
                row[eng] = {"detected": True, "first_alert_ts": first["ts"],
                            "lead_time_min": lead}
                per_engine[eng].append(lead)
            else:
                row[eng] = {"detected": False, "lead_time_min": None}
        results.append(row)

    n = len(results)
    summary = {}
    for eng in ("fusion", "baseline"):
        misses = sum(1 for r in results if not r[eng]["detected"])
        leads = sorted(per_engine[eng])
        summary[eng] = {
            "scenarios": n, "detected": n - misses, "missed": misses,
            "FNR_pct": round(100.0 * misses / n, 1) if n else 0,
            "median_lead_time_min": leads[len(leads) // 2] if leads else None,
        }
    fp_demo = [a for a in alerts if a["engine"] == "fusion"
               and a["severity"] == "ADVISORY"]
    summary["verifier_downgrades"] = len(
        [a for a in fp_demo if a.get("verifier", {}).get("verdict") == "DOWNGRADED"])
    return {"per_scenario": results, "summary": summary}


def print_report(rep):
    s = rep["summary"]
    line = "-" * 78
    print(line)
    print("SENTINEL-X METRICS HARNESS  (all numbers computed from labelled ground truth)")
    print(line)
    print(f"{'Scenario':<10}{'Pattern':<9}{'Zone':<6}{'Fusion':<22}{'Baseline':<22}")
    for r in rep["per_scenario"]:
        f, b = r["fusion"], r["baseline"]
        fs = f"DETECTED  T-{f['lead_time_min']}m" if f["detected"] else "MISSED"
        bs = f"DETECTED  T-{b['lead_time_min']}m" if b["detected"] else "MISSED"
        print(f"{r['scenario']:<10}{str(r['pattern']):<9}{r['zone']:<6}{fs:<22}{bs:<22}")
    print(line)
    for eng in ("fusion", "baseline"):
        e = s[eng]
        print(f"{eng.upper():<10} detected {e['detected']}/{e['scenarios']}  "
              f"FNR {e['FNR_pct']}%  median lead time "
              f"{e['median_lead_time_min']} min")
    print(f"Verifier evidence-cited downgrades (FP control): {s['verifier_downgrades']}")
    print(line)


if __name__ == "__main__":
    con = db.connect()
    rep = evaluate(con)
    print_report(rep)
    out = db.DB_PATH.parent / "metrics.json"
    out.write_text(json.dumps(rep, indent=2))
    print(f"saved -> {out}")
