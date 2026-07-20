"""Alert Explanation service - the transparency layer.

Turns a stored compound alert into a full causal explanation that answers the
operator's first question ("WHY?") with recomputed, deterministic facts:

  factors        - each contributing condition with its weight in the CRS and
                   its normalised share (the contribution bars in the UI)
  confidence     - evidence-based confidence: grows with independent
                   corroborating sources, collapses when the Verifier rebuts
  checklist      - plain-language "why was this generated" lines with live
                   trend deltas pulled from the readings table
  timeline       - when each piece of evidence entered the picture
  counterfactuals- the CRS recomputed with each factor removed (same formula
                   the fusion engine used, ratio-scaled to the stored score)
  cctv           - whether camera analytics corroborate or fail to contradict
  uncertainty    - what the system does NOT yet know (second detector silent,
                   instruments under calibration, single-source evidence)
  chain          - the reasoning pipeline stage by stage

Nothing here is generated free-form: every line is assembled from the same
rows the fusion engine scored. This module never changes a verdict."""
import json

from . import db

# non-sensor condition weights, identical to fusion.evaluate_pattern
COND_WEIGHT = {"permit": 0.6, "bypass": 0.7, "work_order": 0.5, "shift_changeover": 0.4}


def _weight(c):
    if c["type"] == "sensor":
        return (c.get("pct_of_alarm") or 55) / 100.0
    if c["type"] == "work_order":
        return COND_WEIGHT["bypass"] if c.get("detector_bypass") else COND_WEIGHT["work_order"]
    return COND_WEIGHT.get(c["type"], 0.5)


def _source(c):
    return {"sensor": "sensor", "permit": "permit", "work_order": "maintenance",
            "shift_changeover": "people"}.get(c["type"], "context")


def _label(c):
    if c["type"] == "sensor":
        return f"{c['id']} ({c.get('kind', 'sensor')} trend)"
    if c["type"] == "permit":
        return f"{c.get('kind', 'permit').replace('_', ' ')} permit {c['id']}"
    if c["type"] == "work_order":
        return (f"detector bypass {c['id']}" if c.get("detector_bypass")
                else f"open maintenance {c['id']}")
    if c["type"] == "shift_changeover":
        return "shift changeover window"
    return c.get("id", c["type"])


def _crs_formula(base, weight, n_met, changeover_bonus, scoring):
    s = base * weight * (1 + scoring["confluence_bonus"] * (n_met - 1)) + changeover_bonus
    return min(round(s, 3), 1.0)


class Explainer:
    def __init__(self, con, patterns, scoring):
        self.con = con
        self.patterns = {p["pattern_id"]: p for p in patterns}
        self.scoring = scoring

    # ---------- helpers over raw tables ----------
    def _rise(self, sid, t, window_s=900):
        """Change of a sensor over the trailing window, as % of its alarm limit."""
        thr = self.con.execute("SELECT alarm_threshold FROM sensors WHERE sensor_id=?",
                               (sid,)).fetchone()
        v1 = self.con.execute(
            "SELECT value FROM readings WHERE sensor_id=? AND ts<=? ORDER BY ts DESC LIMIT 1",
            (sid, t)).fetchone()
        v0 = self.con.execute(
            "SELECT value FROM readings WHERE sensor_id=? AND ts<=? ORDER BY ts DESC LIMIT 1",
            (sid, t - window_s)).fetchone()
        if not (thr and thr[0] and v1 and v0):
            return None
        return round(100.0 * (v1[0] - v0[0]) / thr[0], 1)

    def _rising_since(self, sid, t):
        """Latest time before t at which the sensor was still at <=50% of its
        value at t: a robust, cheap 'began rising around' estimate."""
        v1 = self.con.execute(
            "SELECT value FROM readings WHERE sensor_id=? AND ts<=? ORDER BY ts DESC LIMIT 1",
            (sid, t)).fetchone()
        if not v1 or v1[0] <= 0:
            return None
        r = self.con.execute(
            "SELECT MAX(ts) FROM readings WHERE sensor_id=? AND ts<=? AND ts>=? AND value<=?",
            (sid, t, t - 4 * 3600, 0.5 * v1[0])).fetchone()
        return r[0] if r and r[0] else None

    def _footprint_workers(self, zone):
        # footprint = anchor + zones adjacent per the same shapely graph fusion used
        from .fusion import zone_adjacency
        zones = {zone} | zone_adjacency(self.con).get(zone, set())
        n = self.con.execute(
            f"SELECT COUNT(*) FROM workers WHERE on_shift=1 AND zone_id IN "
            f"({','.join('?' * len(zones))})", tuple(zones)).fetchone()[0]
        return n, sorted(zones)

    def _calibration_open(self, sid, t):
        return self.con.execute(
            "SELECT wo_id FROM work_orders WHERE sensor_id=? AND kind='calibration' "
            "AND opened_at<=? AND (closed_at IS NULL OR closed_at>?)", (sid, t, t)).fetchone()

    # ---------- main ----------
    def explain(self, alert, cctv_report=None):
        contributing = alert.get("contributing") or []
        if isinstance(contributing, str):
            contributing = json.loads(contributing)
        verifier = alert.get("verifier") or {}
        if isinstance(verifier, str):
            verifier = json.loads(verifier)
        t, zone = alert["ts"], alert["zone_id"]
        pat = self.patterns.get(alert.get("pattern_id"), {})
        pweight = pat.get("weight", 1.0)

        # -- factors + normalised contribution shares --
        raw = [{"label": _label(c), "source": _source(c), "weight": round(_weight(c), 2),
                "zone": c.get("zone", zone)} for c in contributing]
        total = sum(f["weight"] for f in raw) or 1.0
        for f in raw:
            f["share_pct"] = round(100.0 * f["weight"] / total)

        # -- checklist (the "why was this alert generated?" lines) --
        checklist, timeline = [], []
        for c in contributing:
            if c["type"] == "sensor":
                d = self._rise(c["id"], t)
                since = self._rising_since(c["id"], t)
                line = (f"{c['id']} at {c.get('pct_of_alarm', '?')}% of its alarm limit"
                        + (f", +{d}% in the last 15 min" if d and d > 0 else ""))
                checklist.append({"source": "sensor", "text": line})
                if since:
                    timeline.append({"ts": since, "source": "sensor",
                                     "event": f"{c['id']} began trending upward"})
            elif c["type"] == "permit":
                p = self.con.execute("SELECT valid_from FROM permits WHERE permit_id=?",
                                     (c["id"],)).fetchone()
                checklist.append({"source": "permit",
                                  "text": f"{c.get('kind', '').replace('_', ' ')} permit "
                                          f"{c['id']} active in {c.get('zone', zone)}"})
                if p:
                    timeline.append({"ts": p[0], "source": "permit",
                                     "event": f"permit {c['id']} ({c.get('kind', '')}) issued"})
            elif c["type"] == "work_order":
                w = self.con.execute("SELECT opened_at FROM work_orders WHERE wo_id=?",
                                     (c["id"],)).fetchone()
                txt = (f"detector {c.get('sensor_id') or ''} bypassed under {c['id']}"
                       if c.get("detector_bypass") else
                       f"maintenance order {c['id']} open in {c.get('zone', zone)}")
                checklist.append({"source": "maintenance", "text": txt.strip()})
                if w:
                    timeline.append({"ts": w[0], "source": "maintenance",
                                     "event": f"work order {c['id']} opened"
                                              + (" (detector bypass)" if c.get("detector_bypass") else "")})
            elif c["type"] == "shift_changeover":
                co = self.con.execute(
                    "SELECT changeover_ts FROM shift_changeovers WHERE zone_id=? "
                    "ORDER BY ABS(changeover_ts-?) LIMIT 1", (zone, t)).fetchone()
                checklist.append({"source": "people",
                                  "text": "shift changeover within the alignment window"})
                if co:
                    timeline.append({"ts": co[0], "source": "people",
                                     "event": "shift changeover"})
        n_fp, fp_zones = self._footprint_workers(zone)
        checklist.append({"source": "people",
                          "text": f"{n_fp} workers inside the predicted footprint "
                                  f"({', '.join(fp_zones)})"})
        timeline.append({"ts": t, "source": "context",
                         "event": f"pattern {alert.get('pattern_id')} matched, "
                                  f"alert generated (CRS {alert.get('crs')})"})
        timeline.append({"ts": t, "source": "context",
                         "event": f"Verifier verdict: {verifier.get('verdict', 'ENDORSED')}"})
        timeline.sort(key=lambda e: e["ts"])

        # -- CCTV corroboration --
        cctv = None
        if cctv_report:
            near = [e for e in cctv_report.get("events", [])
                    if e["zone_id"] == zone and abs(e["ts"] - t) <= 45 * 60]
            intr = [e for e in near if e["kind"] == "intrusion"]
            occ = 0
            for p in (cctv_report.get("occupancy", {}).get(zone) or []):
                if p["ts"] <= t:
                    occ = p["count"]
            if intr:
                cctv = {"corroborates": True, "camera": intr[0]["camera_id"],
                        "occupancy": occ,
                        "text": f"{intr[0]['camera_id']}: person detected inside the hazard "
                                f"footprint while the risk was building - confidence increased."}
            else:
                cctv = {"corroborates": False, "camera": f"CAM-{zone}", "occupancy": occ,
                        "text": f"CAM-{zone}: no flame, smoke or intrusion signature at alert "
                                f"time ({occ} person(s) visible) - visual check does not "
                                f"contradict the sensor evidence."}

        # -- evidence-based confidence --
        n = len(contributing)
        sensors = [c for c in contributing if c["type"] == "sensor"]
        conf = 0.50 + 0.09 * max(0, n - 1)
        if any((c.get("pct_of_alarm") or 0) >= 80 for c in sensors):
            conf += 0.06
        if len(sensors) >= 2:
            conf += 0.06
        if verifier.get("verdict") == "ENDORSED":
            conf += 0.10
        if cctv and cctv["corroborates"]:
            conf += 0.05
        downgraded = verifier.get("verdict") == "DOWNGRADED"
        if downgraded:
            conf = min(conf, 0.40)
        conf = max(0.15, min(0.97, conf))
        conf_pct = round(conf * 100)
        strength = ("Contradicted" if downgraded else
                    "Strong" if conf_pct >= 85 else
                    "Moderate" if conf_pct >= 65 else "Weak")
        status = ("Downgraded - waiting for corroborating evidence" if downgraded
                  else "Confirmed - response recommended" if alert["severity"] != "ADVISORY"
                  else "Watching - below response threshold")

        # -- counterfactuals: recompute CRS with each factor removed --
        base = max([(c.get("pct_of_alarm") or 55) / 100.0 for c in sensors], default=0.55)
        co_near = self.con.execute(
            "SELECT 1 FROM shift_changeovers WHERE zone_id=? AND ABS(changeover_ts-?)<=? LIMIT 1",
            (zone, t, 45 * 60)).fetchone()
        bonus = self.scoring["changeover_bonus"] if co_near else 0.0
        full = _crs_formula(base, pweight, n, bonus, self.scoring)
        stored = alert.get("crs") or full
        scale = (stored / full) if full else 1.0
        cfs = []
        for i, c in enumerate(contributing):
            rest = contributing[:i] + contributing[i + 1:]
            rbase = max([(x.get("pct_of_alarm") or 55) / 100.0
                         for x in rest if x["type"] == "sensor"], default=0.55)
            rbonus = 0.0 if c["type"] == "shift_changeover" else bonus
            new = round(min(_crs_formula(rbase, pweight, max(len(rest), 1),
                                         rbonus, self.scoring) * scale, 1.0), 3)
            below = new < self.scoring["alert_threshold"]
            cfs.append({"removed": _label(c), "source": _source(c), "crs": new,
                        "drop": round(stored - new, 3),
                        "outcome": ("no alert - below the 0.55 threshold" if below else
                                    "still alerts, at reduced score")})
        cfs.sort(key=lambda x: -x["drop"])

        # -- uncertainty: what the system does NOT yet know --
        uncertainty = []
        contributing_ids = {c.get("id") for c in sensors}
        kinds = {c.get("kind") for c in sensors if c.get("kind")}
        for k in kinds:
            silent = [r["sensor_id"] for r in self.con.execute(
                "SELECT sensor_id FROM sensors WHERE kind=? AND zone_id=?", (k, zone))
                if r["sensor_id"] not in contributing_ids]
            if silent:
                uncertainty.append(f"Evidence incomplete: {k} detector "
                                   f"{', '.join(silent)} in {zone} not yet confirming - "
                                   f"waiting for second-instrument corroboration.")
        for c in sensors:
            wo = self._calibration_open(c["id"], t)
            if wo:
                uncertainty.append(f"{c['id']} is under open calibration order {wo[0]} - "
                                   f"reading reliability degraded.")
        if len(sensors) == 1 and not uncertainty:
            uncertainty.append("Single-instrument sensor evidence; permit and maintenance "
                               "context provide the independent corroboration.")

        # -- reasoning chain --
        n_sens = self.con.execute("SELECT COUNT(*) FROM sensors").fetchone()[0]
        chain = [
            {"step": "Sensor Stream", "note": f"{n_sens} channels at 1-min resolution"},
            {"step": "Trend Analysis", "note":
                f"EWMA z-score + IsolationForest flagged {len(sensors)} trending signal(s)"},
            {"step": "Pattern Match", "note":
                f"{alert.get('pattern_id')} archetype matched in {zone} "
                f"({n} conditions aligned)"},
            {"step": "Verifier", "note": verifier.get("verdict", "ENDORSED"),
             "state": "down" if downgraded else "ok"},
            {"step": "CRS", "note": f"{stored} · confidence {conf_pct}%"},
            {"step": "Response", "note":
                "downgraded to advisory watch" if downgraded else
                ("evacuation + isolation orchestrated" if alert["severity"] == "CRITICAL"
                 else "response recommended" if alert["severity"] == "HIGH"
                 else "advisory watch")},
        ]

        return {
            "alert_id": alert["alert_id"], "pattern_id": alert.get("pattern_id"),
            "zone_id": zone, "ts": t, "crs": stored, "severity": alert["severity"],
            "confidence_pct": conf_pct, "evidence_strength": strength, "status": status,
            "factors": raw, "checklist": checklist, "timeline": timeline,
            "counterfactuals": cfs, "cctv": cctv, "uncertainty": uncertainty,
            "chain": chain, "workers_in_footprint": n_fp,
            "downgraded": downgraded,
            "verifier": verifier,
        }
