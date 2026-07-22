"""Sentinel-X API - serves the dashboard and all module data (multi-template).

    uvicorn api.main:app --port 8000     ->  http://localhost:8000

Every data endpoint accepts an optional ?plant=<template> (steel|fuels|chemical|
or any ingested plant). Omitted => the default (steel). Data is read from
output/<plant>.db (run `python run_demo.py` first). Heavy objects (RAG index,
pattern library) are plant-independent and built once.
"""
import json
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sentinelx import db                              # noqa: E402
from sentinelx.metrics import evaluate               # noqa: E402
from sentinelx.rag import RegulatoryRAG              # noqa: E402
from sentinelx.fusion import load_patterns, zone_adjacency   # noqa: E402
from sentinelx.compliance import ComplianceAuditor, PermitIntelligence   # noqa: E402
from sentinelx.orchestrator import Orchestrator     # noqa: E402
from sentinelx.profiles import template_index       # noqa: E402

app = FastAPI(title="Sentinel-X", version="0.3")
ROOT = Path(__file__).resolve().parent.parent
DASH = ROOT / "dashboard" / "index.html"

_RAG = None
_PATTERNS = None


def con(plant=None):
    """Connect to a template's DB; 404 if that template hasn't been built yet."""
    path = db.path_for(plant)
    if plant and plant not in ("steel", "default") and not path.exists():
        raise HTTPException(status_code=404,
                            detail=f"template '{plant}' not built. Run: python run_demo.py --template {plant}")
    return db.connect(path)


def rag():
    global _RAG
    if _RAG is None:
        _RAG = RegulatoryRAG()
    return _RAG


def patterns():
    global _PATTERNS
    if _PATTERNS is None:
        _PATTERNS, _ = load_patterns()
    return _PATTERNS


@app.get("/")
def index():
    return FileResponse(DASH)


@app.get("/api/templates")
def templates():
    """Registered plant templates + any ingested plants found in output/*.db."""
    idx = template_index()
    known = {t["key"] for t in idx}
    for t in idx:
        t["built"] = db.path_for(t["key"]).exists()
    # plants created by the CSV loader (python -m sentinelx.ingest) are DBs on
    # disk with plant_meta but no registry entry - list them too
    for f in sorted(db.OUT_DIR.glob("*.db")):
        key = "steel" if f.name == "sentinelx.db" else f.stem
        if key in known:
            continue
        try:
            c = db.connect(f)
            meta = {r["key"]: r["value"] for r in c.execute("SELECT key, value FROM plant_meta")}
            nz = c.execute("SELECT COUNT(*) FROM zones").fetchone()[0]
            ns = c.execute("SELECT COUNT(*) FROM sensors").fetchone()[0]
            nsc = c.execute("SELECT COUNT(*) FROM scenarios").fetchone()[0]
            idx.append({"key": key, "name": meta.get("name", key), "site": meta.get("site", ""),
                        "sector": meta.get("sector", "ingested"), "zones": nz, "sensors": ns,
                        "scenarios": nsc, "built": True, "ingested": True})
        except Exception:
            continue
    return {"templates": idx, "default": "steel"}


def _plant_meta(c):
    return {r["key"]: r["value"] for r in c.execute("SELECT key, value FROM plant_meta")}


@app.get("/api/plant")
def plant(plant: str = None):
    c = con(plant)
    zones = [{"type": "Feature", "properties": {"zone_id": r["zone_id"], "name": r["name"],
                                                "hazard_class": r["hazard_class"]},
              "geometry": json.loads(r["geojson"])}
             for r in c.execute("SELECT * FROM zones")]
    sensors = db.rows_to_dicts(c.execute("SELECT * FROM sensors").fetchall())
    adj = {z: sorted(list(s)) for z, s in zone_adjacency(c).items()}
    return {"meta": _plant_meta(c), "adjacency": adj,
            "zones": {"type": "FeatureCollection", "features": zones}, "sensors": sensors}


@app.get("/api/alerts")
def alerts(plant: str = None):
    c = con(plant)
    return db.rows_to_dicts(c.execute("SELECT * FROM alerts ORDER BY ts").fetchall())


@app.get("/api/scenarios")
def scenarios(plant: str = None):
    c = con(plant)
    return db.rows_to_dicts(c.execute("SELECT * FROM scenarios ORDER BY onset_ts").fetchall())


@app.get("/api/timeline")
def timeline(step_min: int = 5, plant: str = None):
    c = con(plant)
    df = pd.read_sql("SELECT ts, sensor_id, value FROM readings ORDER BY ts", c)
    t0 = int(df.ts.min())
    df["bucket"] = ((df.ts - t0) // (step_min * 60)) * (step_min * 60) + t0
    agg = df.groupby(["sensor_id", "bucket"]).value.mean().reset_index()
    out = {sid: {"ts": g.bucket.tolist(), "value": [round(v, 2) for v in g.value]}
           for sid, g in agg.groupby("sensor_id")}
    return {"t0": t0, "t1": int(df.ts.max()), "series": out}


@app.get("/api/metrics")
def metrics(plant: str = None):
    mfile = db.metrics_path_for(plant)
    if mfile.exists():
        return JSONResponse(json.loads(mfile.read_text()))
    return evaluate(con(plant))


@app.get("/api/workers")
def workers(plant: str = None):
    c = con(plant)
    ws = db.rows_to_dicts(c.execute("SELECT * FROM workers").fetchall())
    ms = db.rows_to_dicts(c.execute("SELECT * FROM muster_points").fetchall())
    by_zone = {}
    for w in ws:
        by_zone[w["zone_id"]] = by_zone.get(w["zone_id"], 0) + 1
    return {"workers": ws, "muster_points": ms, "headcount_by_zone": by_zone,
            "total_on_shift": sum(1 for w in ws if w.get("on_shift"))}


@app.get("/api/permits")
def permits(plant: str = None):
    return PermitIntelligence(con(plant)).conflicts()


@app.get("/api/patterns")
def patterns_endpoint():
    pats, scoring = load_patterns()
    return {"patterns": pats, "scoring": scoring}


@app.get("/api/rag/search")
def rag_search(q: str, k: int = 5):
    if not q or not q.strip():
        raise HTTPException(status_code=400, detail="query 'q' is required")
    results = rag().cite(q, k=k)
    if isinstance(results, dict):
        results = [results]
    return {"query": q, "results": results}


@app.get("/api/compliance")
def compliance(plant: str = None):
    import time
    report = ComplianceAuditor(con(plant), rag(), patterns()).audit()
    report["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    return report


@app.get("/api/cctv")
def cctv(plant: str = None):
    """CCTV Analytics Agent: per-zone occupancy, PPE violations, intrusions."""
    from sentinelx.cctv import CCTVAnalytics
    return CCTVAnalytics(con(plant)).report()


@app.get("/api/explain/{alert_id}")
def explain(alert_id: int, plant: str = None):
    """Full causal explanation of a compound alert: factor contributions,
    evidence-based confidence, counterfactual CRS deltas, evidence timeline,
    CCTV corroboration and explicit uncertainty. Deterministic; recomputed
    from the same rows the fusion engine scored."""
    from sentinelx.explain import Explainer
    from sentinelx.cctv import CCTVAnalytics
    c = con(plant)
    row = c.execute("SELECT * FROM alerts WHERE alert_id = ?", (alert_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail=f"alert {alert_id} not found")
    alert = db.rows_to_dicts([row])[0]
    if alert["engine"] != "fusion":
        raise HTTPException(status_code=400,
                            detail="explanations apply to fusion compound alerts only")
    pats, scoring = load_patterns()
    return Explainer(c, pats, scoring).explain(alert, CCTVAnalytics(c).report())


@app.get("/api/health")
def health(plant: str = None):
    """System health: every data feed the AI reasons over, and whether it is
    reporting. Sensors count as healthy when they have readings in the loaded
    window; one camera per zone (CCTV agent)."""
    c = con(plant)
    n_sens = c.execute("SELECT COUNT(*) FROM sensors").fetchone()[0]
    reporting = c.execute("SELECT COUNT(DISTINCT sensor_id) FROM readings").fetchone()[0]
    n_cams = c.execute("SELECT COUNT(*) FROM zones").fetchone()[0]
    return {"sensors_total": n_sens, "sensors_reporting": min(reporting, n_sens),
            "cameras_online": n_cams,
            "feeds_total": n_sens + n_cams,
            "feeds_healthy": min(reporting, n_sens) + n_cams,
            "patterns_loaded": len(patterns()),
            "clauses_indexed": len(rag().chunks)}


@app.post("/api/plant/layout")
def plant_layout(payload: dict):
    """Align-zones mode: persist dragged zone centres so the plant layout matches
    an uploaded real map. Zone width/height are preserved; adjacency, the twin
    layout and evacuation routing all recompute from the new geometry."""
    plant_key = payload.get("plant") or "steel"
    centers = payload.get("centers") or {}
    if not centers:
        raise HTTPException(status_code=400, detail="centers required")
    c = con(plant_key)
    for zid, ll in centers.items():
        row = c.execute("SELECT geojson FROM zones WHERE zone_id=?", (zid,)).fetchone()
        if not row:
            continue
        ring = json.loads(row["geojson"])["coordinates"][0]
        xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        lon, lat = float(ll[0]), float(ll[1])
        x0, y0, x1, y1 = lon - w / 2, lat - h / 2, lon + w / 2, lat + h / 2
        gj = {"type": "Polygon",
              "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}
        c.execute("UPDATE zones SET geojson=? WHERE zone_id=?", (json.dumps(gj), zid))
    c.commit()
    # write back into the template JSON too, so rebuilds keep the alignment
    from sentinelx.profiles import TEMPLATES_DIR
    f = TEMPLATES_DIR / f"{plant_key}.json"
    if f.exists():
        try:
            t = json.loads(f.read_text(encoding="utf-8"))
            for z in t.get("zones", []):
                if z[0] in centers:
                    z[3] = [round(float(centers[z[0]][0]), 6), round(float(centers[z[0]][1]), 6)]
            f.write_text(json.dumps(t, indent=2), encoding="utf-8")
        except Exception:
            pass
    return {"ok": True, "updated": sorted(centers)}


# ---------------- LIVE STREAMING (Live Twin tab) ----------------
import threading
import time as _time
from collections import deque

_LIVE = {"buf": deque(maxlen=800), "seq": 0, "running": False, "plant": None,
         "speed": 5.0, "count": 0, "thread": None}
_LIVE_LOCK = threading.Lock()


def _live_emit(t, sid, val, src):
    with _LIVE_LOCK:
        _LIVE["seq"] += 1
        _LIVE["buf"].append({"seq": _LIVE["seq"], "t": int(t), "sensor_id": str(sid),
                             "value": float(val), "src": src})
        _LIVE["count"] += 1


def _live_worker(plant):
    """Replays the plant's stored readings as a live stream, one minute-batch per
    tick (tick period = 1/speed seconds), looping at end of day."""
    c = db.connect(db.path_for(plant))
    rows = c.execute("SELECT ts, sensor_id, value FROM readings ORDER BY ts").fetchall()
    c.close()
    from itertools import groupby
    groups = [(k, [(r["sensor_id"], r["value"]) for r in g])
              for k, g in groupby(rows, key=lambda r: r["ts"])]
    i = 0
    while _LIVE["running"] and _LIVE["plant"] == plant:
        ts, batch = groups[i % len(groups)]
        for sid, val in batch:
            _live_emit(ts, sid, val, "sim")
        i += 1
        _time.sleep(max(0.05, 1.0 / max(_LIVE["speed"], 0.1)))


@app.post("/api/live/start")
def live_start(payload: dict = None):
    payload = payload or {}
    plant = payload.get("plant") or "steel"
    if not db.path_for(plant).exists() and plant != "steel":
        raise HTTPException(status_code=404, detail=f"plant '{plant}' not built")
    _LIVE["running"] = False
    with _LIVE_LOCK:
        _LIVE["buf"].clear()
        _LIVE["plant"] = plant
        _LIVE["speed"] = float(payload.get("speed") or 5)
        _LIVE["count"] = 0
        _LIVE["running"] = True
    th = threading.Thread(target=_live_worker, args=(plant,), daemon=True)
    _LIVE["thread"] = th
    th.start()
    return {"ok": True, "plant": plant, "speed": _LIVE["speed"]}


@app.post("/api/live/stop")
def live_stop():
    _LIVE["running"] = False
    return {"ok": True}


@app.post("/api/live/push")
def live_push(payload: dict):
    """External integration point: POST {sensor_id, value, ts?} from any system
    (OPC-UA bridge, MQTT consumer, PLC gateway, curl) and it appears on the Live
    Twin instantly."""
    sid, val = payload.get("sensor_id"), payload.get("value")
    if sid is None or val is None:
        raise HTTPException(status_code=400, detail="sensor_id and value are required")
    _live_emit(payload.get("ts") or _time.time(), sid, val, "ext")
    return {"ok": True, "seq": _LIVE["seq"]}


@app.get("/api/live/poll")
def live_poll(since: int = 0):
    with _LIVE_LOCK:
        ev = [e for e in _LIVE["buf"] if e["seq"] > since][-300:]
    return {"events": ev, "running": _LIVE["running"], "plant": _LIVE["plant"],
            "speed": _LIVE["speed"], "count": _LIVE["count"]}


@app.post("/api/ingest/upload")
def ingest_upload(payload: dict):
    """Data Studio: ingest uploaded time-series rows as a new plant."""
    import re
    import pandas as pd
    from sentinelx.ingest import ingest as run_ingest
    name = (payload.get("name") or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9_-]{2,24}", name):
        raise HTTPException(status_code=400, detail="name must be 2-24 chars of a-z 0-9 _ -")
    readings = payload.get("readings") or []
    sensors = payload.get("sensors") or []
    if len(readings) < 100 or not sensors:
        raise HTTPException(status_code=400, detail="need readings (>=100 rows) and sensors meta")
    updir = db.OUT_DIR / "upload_csv"
    updir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(readings, columns=["ts", "sensor_id", "value"]).to_csv(updir / "readings.csv", index=False)
    pd.DataFrame(sensors, columns=["sensor_id", "zone_id", "kind", "alarm_threshold", "unit"]
                 ).to_csv(updir / "sensors.csv", index=False)
    try:
        run_ingest(str(updir / "readings.csv"), name, str(updir / "sensors.csv"),
                   site=payload.get("site", "uploaded data"), sector="time-series upload")
    except SystemExit as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True, "key": name}


@app.post("/api/ingest/demo")
def ingest_demo():
    """Data Studio: build the bundled TEP-style continuous-process demo plant."""
    from sentinelx.ingest import make_tep
    if not db.path_for("tep").exists():
        make_tep()
    return {"ok": True, "key": "tep"}


@app.post("/api/templates/build")
def build_template(tpl: dict):
    """Self-serve plant creation: validate a template JSON, save it to templates/,
    run the full pipeline on it, and register it so it appears in the picker."""
    import re
    from sentinelx.profiles import _REQUIRED, TEMPLATES_DIR, TEMPLATES
    from sentinelx.scenario_engine import generate
    from sentinelx.anomaly import load_readings, compute_signals, run_baseline
    from sentinelx.fusion import FusionEngine
    from sentinelx.verifier import Verifier

    key = tpl.get("key") or ""
    if not re.fullmatch(r"[a-z0-9_-]{2,24}", key):
        raise HTTPException(status_code=400, detail="key must be 2-24 chars of a-z 0-9 _ -")
    if key in ("steel", "default", "sentinelx"):
        raise HTTPException(status_code=400, detail=f"'{key}' is a reserved key")
    missing = [k for k in _REQUIRED if k not in tpl]
    if missing:
        raise HTTPException(status_code=400, detail=f"missing keys: {missing}")
    if not tpl["zones"] or not tpl["sensors"]:
        raise HTTPException(status_code=400, detail="need at least one zone and one sensor")

    TEMPLATES_DIR.mkdir(exist_ok=True)
    (TEMPLATES_DIR / f"{key}.json").write_text(json.dumps(tpl, indent=2), encoding="utf-8")

    c = db.connect(db.path_for(key))
    generate(c, template=tpl)
    sig = compute_signals(load_readings(c))
    run_baseline(sig, c)
    FusionEngine(c, rag=rag()).run(sig, verifier=Verifier())
    rep = evaluate(c)
    db.metrics_path_for(key).write_text(json.dumps(rep, indent=2))
    TEMPLATES[key] = tpl          # live-register for this server process
    return {"ok": True, "key": key, "summary": rep["summary"]}


@app.get("/api/orchestrate/{alert_id}")
def orchestrate(alert_id: int, plant: str = None):
    c = con(plant)
    row = c.execute("SELECT * FROM alerts WHERE alert_id = ?", (alert_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail=f"alert {alert_id} not found")
    alert = db.rows_to_dicts([row])[0]
    if alert["engine"] != "fusion":
        raise HTTPException(status_code=400,
                            detail="orchestration applies to fusion compound alerts only")
    return Orchestrator(c, rag=rag()).orchestrate(alert)


@app.get("/api/chat")
def chat(q: str, plant: str = None):
    """Text-to-SQL & General Q&A Agent: translates natural language queries into SQLite commands, or responds directly."""
    if not q or not q.strip():
        raise HTTPException(status_code=400, detail="Query parameter 'q' is required")
    
    c = con(plant)
    sql_query = None
    text_response = None
    explanation = ""
    
    classification_prompt = """
    You are the Sentinel-X AI helper. You must decide how to handle the user's question.
    The user might ask a database query (e.g. counting workers, showing permits, listing sensors) OR they might ask a general safety/operational question (e.g. explaining a standard, or describing safety concepts).
    
    Our SQLite database has the following tables:
    - zones (zone_id TEXT, name TEXT, hazard_class TEXT, geojson TEXT)
    - sensors (sensor_id TEXT, zone_id TEXT, kind TEXT, alarm_threshold REAL, unit TEXT, status TEXT)
    - readings (ts INTEGER, sensor_id TEXT, value REAL)
    - permits (permit_id TEXT, kind TEXT, zone_id TEXT, valid_from INTEGER, valid_to INTEGER, status TEXT, issued_by TEXT)
    - work_orders (wo_id TEXT, zone_id TEXT, sensor_id TEXT, kind TEXT, status TEXT, detector_bypass INTEGER, opened_at INTEGER, closed_at INTEGER)
    - shift_changeovers (zone_id TEXT, changeover_ts INTEGER)
    - scenarios (scenario_id TEXT, pattern_id TEXT, zone_id TEXT, onset_ts INTEGER, critical_ts INTEGER, is_hazard INTEGER, description TEXT)
    - alerts (alert_id INTEGER, ts INTEGER, engine TEXT, pattern_id TEXT, pattern_name TEXT, zone_id TEXT, severity TEXT, crs REAL, contributing TEXT, counterfactual TEXT, citation TEXT, verifier TEXT, narrative TEXT)
    - workers (worker_id TEXT, name TEXT, role TEXT, zone_id TEXT, on_shift INTEGER)

    Analyze the question:
    1. If the question requires querying the database (e.g., counting elements, querying sensors, looking up active alerts, finding active permits, or checking workers/casualties in a zone), generate a read-only SQLite SELECT query.
       Respond with JSON format: {{"type": "sql", "content": "SELECT ..."}}
    2. If the question is conversational or general safety theory (e.g. "What is the Swiss Cheese model?", "Explain hot work procedures", "How does the verifier work?"), respond directly in natural language.
       Respond with JSON format: {{"type": "text", "content": "The Swiss Cheese model is..."}}
    
    Return ONLY raw JSON. No markdown wrapper, no extra characters.
    
    Question: {question}
    """
    
    import os
    has_llm = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
    if has_llm:
        try:
            from sentinelx.llm import call_llm
            import json as py_json
            raw_res = call_llm(classification_prompt.format(question=q))
            if raw_res:
                raw_res = raw_res.strip().replace("```json", "").replace("```", "").strip()
                res_obj = py_json.loads(raw_res)
                
                if res_obj.get("type") == "sql":
                    sql_query = res_obj.get("content", "").strip()
                    explanation = "SQL query generated dynamically using safety LLM agent."
                else:
                    text_response = res_obj.get("content", "")
                    explanation = "Conversational answer provided by safety LLM agent."
        except Exception as e:
            explanation = f"LLM client error: {e.__class__.__name__}. Falling back to local keyword parsing."
            
    # Local matching fallback (if offline or key missing or if LLM failed)
    if not sql_query and not text_response:
        ql = q.lower()
        if "permit" in ql:
            sql_query = "SELECT permit_id, kind, zone_id, status FROM permits ORDER BY valid_from DESC LIMIT 10"
            explanation = "Local Match: matched 'permit'. Returning recent permits."
        elif "sensor" in ql:
            sql_query = "SELECT sensor_id, zone_id, kind, alarm_threshold, unit FROM sensors LIMIT 15"
            explanation = "Local Match: matched 'sensor'. Returning plant sensors."
        elif "alert" in ql or "warning" in ql:
            sql_query = "SELECT alert_id, ts, engine, pattern_name, zone_id, severity, crs FROM alerts ORDER BY ts DESC LIMIT 10"
            explanation = "Local Match: matched 'alert'. Returning recent alerts."
        elif "zone" in ql:
            sql_query = "SELECT zone_id, name, hazard_class FROM zones"
            explanation = "Local Match: matched 'zone'. Returning plant departments."
        elif "work order" in ql or "maintenance" in ql:
            sql_query = "SELECT wo_id, zone_id, sensor_id, kind, status FROM work_orders LIMIT 10"
            explanation = "Local Match: matched 'work order'. Returning active maintenance queue."
        elif "worker" in ql or "headcount" in ql or "people" in ql or "person" in ql or "casualt" in ql or "how many" in ql:
            sql_query = "SELECT zone_id, count(*) as worker_count FROM workers GROUP BY zone_id"
            explanation = "Local Match: matched headcount/worker query. Returning current workers by zone."
        else:
            text_response = "I am Sentinel-X, your industrial safety copilot. I can query active permits, sensors, and worker counts. To enable AI safety reasoning, please set the ANTHROPIC_API_KEY environment variable. Currently showing latest alerts."
            sql_query = "SELECT alert_id, ts, pattern_name, zone_id, severity FROM alerts ORDER BY ts DESC LIMIT 5"
            explanation = "Local Match Default: returning last 5 system alerts."

    # If we have a direct natural language text response, pack it into results format
    if text_response:
        return {
            "query": q,
            "sql": "General Q&A Conversation",
            "explanation": explanation,
            "results": [{"Response": text_response}]
        }

    # Otherwise, execute the SQLite query
    if sql_query:
        if not sql_query.strip().lower().startswith("select"):
            return {
                "query": q,
                "sql": sql_query,
                "explanation": "Refused: only read-only SELECT queries are executed.",
                "results": []
            }
        try:
            cursor = c.cursor()
            cursor.execute(sql_query)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
            results = [dict(zip(columns, row)) for row in rows]
            return {
                "query": q,
                "sql": sql_query,
                "explanation": explanation,
                "results": results
            }
        except Exception as e:
            return {
                "query": q,
                "sql": sql_query,
                "explanation": f"Failed to execute generated query. Error: {str(e)}",
                "results": []
            }
