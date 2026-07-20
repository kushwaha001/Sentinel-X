"""Risk Fusion Agent (deterministic core).

Operationalizes the Swiss Cheese Model: matches named compound-risk patterns
over a live context graph (zones + adjacency + sensors + permits + work orders
+ changeovers), computes the Compound Risk Score (CRS), and emits alerts with
an auto-generated COUNTERFACTUAL panel proving that no single sensor would
have fired ("the metric that saves lives" made visible).

LLM involvement is optional and additive (narrative polish via agents/llm.py);
the safety logic itself is reproducible code - by design.
"""
import json
from pathlib import Path

import yaml
from shapely.geometry import shape

from . import db

PATTERNS_PATH = Path(__file__).resolve().parent / "patterns.yaml"
SEVERITY_ORDER = ["ADVISORY", "HIGH", "CRITICAL"]


def load_patterns(path=PATTERNS_PATH):
    cfg = yaml.safe_load(Path(path).read_text())
    return cfg["patterns"], cfg["scoring"]


def zone_adjacency(con):
    zones = {r["zone_id"]: shape(json.loads(r["geojson"]))
             for r in con.execute("SELECT zone_id, geojson FROM zones")}
    adj = {z: set() for z in zones}
    for a, ga in zones.items():
        for b, gb in zones.items():
            if a != b and ga.buffer(0.0009).intersects(gb):
                adj[a].add(b)
    return adj


def scope_zones(anchor, scopes, adj):
    out = set()
    if "same" in scopes:
        out.add(anchor)
    if "adjacent" in scopes:
        out |= adj[anchor]
    return out


class FusionEngine:
    def __init__(self, con, rag=None, step_min=5):
        self.con = con
        self.rag = rag
        self.step = step_min
        self.patterns, self.scoring = load_patterns()
        self.adj = zone_adjacency(con)
        self.sensors = db.rows_to_dicts(con.execute("SELECT * FROM sensors").fetchall())
        self.permits = db.rows_to_dicts(con.execute("SELECT * FROM permits").fetchall())
        self.wos = db.rows_to_dicts(con.execute("SELECT * FROM work_orders").fetchall())
        self.changeovers = [dict(r) for r in con.execute("SELECT * FROM shift_changeovers")]
        self.last_fire = {}   # (pattern_id, zone) -> ts, for cooldown

    # ---------- context lookups at time t ----------
    def active_permits(self, t, zones, kind=None):
        return [p for p in self.permits
                if p["valid_from"] <= t <= p["valid_to"] and p["zone_id"] in zones
                and (kind is None or p["kind"] == kind)]

    def open_wos(self, t, zones, bypass=None, kind=None):
        return [w for w in self.wos
                if w["opened_at"] <= t and (w["closed_at"] is None or w["closed_at"] > t)
                and w["zone_id"] in zones
                and (bypass is None or w["detector_bypass"] == bypass)
                and (kind is None or w["kind"] == kind)]

    def changeover_near(self, t, zones, window_min):
        w = window_min * 60
        return [c for c in self.changeovers
                if c["zone_id"] in zones and abs(c["changeover_ts"] - t) <= w]

    def trending_sensors(self, sig_t, zones, kind, min_ratio, exclude=None):
        rows = sig_t[(sig_t["zone_id"].isin(zones)) & (sig_t["kind"] == kind) &
                     (sig_t["trending"]) & (sig_t["ratio"] >= min_ratio)]
        if exclude:
            rows = rows[~rows["sensor_id"].isin(exclude)]
        return rows.to_dict("records")

    # ---------- pattern evaluation ----------
    def evaluate_pattern(self, pat, anchor, t, sig_t):
        met, contributing, used_sensors = [], [], set()
        for cond in pat["conditions"]:
            zs = scope_zones(anchor, cond.get("zone_scope", ["same"]), self.adj)
            ctype = cond["type"]
            if ctype in ("sensor_trend", "second_sensor_trend"):
                hits = self.trending_sensors(
                    sig_t, zs, cond["kind"], cond["min_ratio"],
                    exclude=used_sensors if ctype == "second_sensor_trend" else None)
                if not hits:
                    return None
                h = max(hits, key=lambda r: r["ratio"])
                used_sensors.add(h["sensor_id"])
                met.append(("sensor", h["ratio"]))
                contributing.append({
                    "type": "sensor", "id": h["sensor_id"], "zone": h["zone_id"],
                    "kind": cond["kind"],
                    "value": round(h["value"], 2), "unit": h["unit"],
                    "alarm_threshold": h["alarm_threshold"],
                    "pct_of_alarm": round(100 * h["ratio"], 1),
                    "individually_alarming": bool(h["ratio"] >= 1.0)})
            elif ctype == "permit_active":
                hits = self.active_permits(t, zs, cond["kind"])
                if not hits:
                    return None
                p = hits[0]
                met.append(("permit", 0.6))
                contributing.append({"type": "permit", "id": p["permit_id"],
                                     "kind": p["kind"], "zone": p["zone_id"],
                                     "individually_alarming": False})
            elif ctype == "detector_bypass":
                hits = self.open_wos(t, zs, bypass=1)
                if not hits:
                    return None
                w = hits[0]
                met.append(("bypass", 0.7))
                contributing.append({"type": "work_order", "id": w["wo_id"],
                                     "kind": w["kind"], "zone": w["zone_id"],
                                     "detector_bypass": True, "sensor_id": w["sensor_id"],
                                     "individually_alarming": False})
            elif ctype == "open_work_order":
                hits = self.open_wos(t, zs)
                if not hits:
                    return None
                w = hits[0]
                met.append(("work_order", 0.5))
                contributing.append({"type": "work_order", "id": w["wo_id"],
                                     "kind": w["kind"], "zone": w["zone_id"],
                                     "detector_bypass": bool(w["detector_bypass"]),
                                     "individually_alarming": False})
            elif ctype == "shift_changeover":
                hits = self.changeover_near(t, zs, cond.get("window_min", 30))
                if not hits:
                    return None
                met.append(("changeover", 0.4))
                contributing.append({"type": "shift_changeover", "zone": anchor,
                                     "individually_alarming": False})
        return met, contributing

    def crs(self, pat, met, t, anchor):
        s = self.scoring
        base = max((v for k, v in met if k == "sensor"), default=0.55)
        score = base * pat["weight"] * (1 + s["confluence_bonus"] * (len(met) - 1))
        if self.changeover_near(t, {anchor}, 45):
            score += s["changeover_bonus"]
        return min(round(score, 3), 1.0)

    @staticmethod
    def counterfactual(contributing):
        sensor_sigs = [c for c in contributing if c["type"] == "sensor"]
        none_alarming = all(not c["individually_alarming"] for c in contributing)
        return {
            "no_single_sensor_alarming": none_alarming,
            "statement": ("No individual signal exceeded its standalone alarm threshold. "
                          "A per-sensor threshold system remains silent on this state."
                          if none_alarming else
                          "At least one signal independently crossed its alarm threshold; "
                          "fusion additionally established the compound context."),
            "signals": [
                {"id": c["id"], "value": c.get("value"),
                 "pct_of_alarm": c.get("pct_of_alarm"),
                 "standalone_alarm": c["individually_alarming"]}
                for c in sensor_sigs],
        }

    # ---------- main sweep ----------
    def run(self, sig, verifier=None, llm=None):
        times = sorted(sig["ts"].unique())
        times = times[:: self.step]
        zones = [r["zone_id"] for r in self.con.execute("SELECT zone_id FROM zones")]
        n_alerts = 0
        for t in times:
            sig_t = sig[sig["ts"] == t]
            if sig_t.empty:
                continue
            for pat in self.patterns:
                for anchor in zones:
                    key = (pat["pattern_id"], anchor)
                    if key in self.last_fire and t - self.last_fire[key] < self.scoring["cooldown_min"] * 60:
                        continue
                    res = self.evaluate_pattern(pat, anchor, t, sig_t)
                    if not res:
                        continue
                    met, contributing = res
                    crs = self.crs(pat, met, t, anchor)
                    if crs < self.scoring["alert_threshold"]:
                        continue
                    severity = pat["severity_floor"] if crs >= self.scoring["critical_threshold"] \
                        else ("HIGH" if crs >= 0.65 else "ADVISORY")
                    if SEVERITY_ORDER.index(severity) > SEVERITY_ORDER.index(pat["severity_floor"]):
                        severity = pat["severity_floor"]
                    citation = self.rag.cite(pat["regulatory_query"]) if self.rag else {}
                    verdict = verifier.review(self, t, contributing, crs) if verifier else \
                        {"verdict": "ENDORSED", "evidence": []}
                    if verdict["verdict"] == "DOWNGRADED":
                        severity = "ADVISORY"
                    cf = self.counterfactual(contributing)
                    narrative = llm.narrate(pat, contributing, cf, citation) if llm else \
                        (f"Pattern {pat['pattern_id']} '{pat['name']}' matched in {anchor} "
                         f"(CRS {crs}). {cf['statement']}")
                    self.con.execute(
                        "INSERT INTO alerts (ts, engine, pattern_id, pattern_name, zone_id,"
                        " severity, crs, contributing, counterfactual, citation, verifier, narrative)"
                        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (int(t), "fusion", pat["pattern_id"], pat["name"], anchor, severity,
                         crs, json.dumps(contributing), json.dumps(cf),
                         json.dumps(citation), json.dumps(verdict), narrative))
                    self.last_fire[key] = t
                    n_alerts += 1
        self.con.commit()
        print(f"[fusion] sweep complete: {n_alerts} compound alert(s) emitted "
              f"(step={self.step} min, {len(self.patterns)} patterns).")
        return n_alerts
