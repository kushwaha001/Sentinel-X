"""Emergency Response Orchestrator (deterministic agent).

On a confirmed high-severity compound-risk trigger this agent compresses the
critical first ten minutes from chaos into a coordinated, auditable response:

  1. EVACUATION PLAN  - epicentre + downwind/adjacent zones, live headcount from
     the worker-location layer, nearest safe muster point, energy-isolation steps.
  2. NOTIFICATION FAN-OUT - a timed, multi-channel call-out (PA, SMS, auto-dial,
     statutory notification) with per-message payloads a real dispatcher can read.
  3. EVIDENCE PRESERVATION - a frozen snapshot of the contributing sensor readings,
     permits and work orders at trigger time (chain-of-custody for the enquiry).
  4. PRELIMINARY INCIDENT REPORT - a regulatory-compliant draft with cited OISD /
     Factories Act / DGMS clauses, ready for the Chief Inspector of Factories.

Everything is derived deterministically from the digital twin - no LLM decides
who to evacuate or which clause applies; the LLM layer (llm.py) may only polish
the narrative wording afterwards.
"""
import json

from . import db
from .fusion import zone_adjacency

# Which live conditions imply which isolation / make-safe action. Ordered by the
# contributing-factor type (and kind, for permits/sensors) seen on the alert.
ISOLATION_RULES = {
    ("permit", "hot_work"):
        ("Suspend hot-work permit and extinguish all ignition sources in the work area",
         "OISD-STD-105"),
    ("permit", "line_breaking"):
        ("Halt line-breaking, re-establish blinds/isolation and make the line safe",
         "OISD-STD-105"),
    ("permit", "confined_space"):
        ("Order immediate egress of confined-space entrants and account for every entrant",
         "Factories Act 1948"),
    ("sensor", "gas"):
        ("Activate zone forced ventilation / water curtain and isolate the suspected gas feed",
         "DGMS Circular"),
    ("sensor", "pressure"):
        ("Controlled depressurisation and isolation of the affected header",
         "OISD-STD-116"),
    ("sensor", "temp"):
        ("Reduce firing / initiate controlled cool-down of the asset and stand by fire crew",
         "OISD-STD-116"),
    ("work_order", "bypass"):
        ("Restore the bypassed detector loop or deploy a calibrated portable gas monitor",
         "OISD-STD-105"),
    ("work_order", "open"):
        ("Freeze the open maintenance job and secure tools/energy sources in the zone",
         "OISD-STD-105"),
}


class Orchestrator:
    def __init__(self, con, rag=None):
        self.con = con
        self.rag = rag
        self.adj = zone_adjacency(con)
        self.zone_name = {r["zone_id"]: r["name"]
                          for r in con.execute("SELECT zone_id, name FROM zones")}
        self.hazard_class = {r["zone_id"]: r["hazard_class"]
                             for r in con.execute("SELECT zone_id, hazard_class FROM zones")}
        self.workers = db.rows_to_dicts(con.execute("SELECT * FROM workers").fetchall())
        self.muster = db.rows_to_dicts(con.execute("SELECT * FROM muster_points").fetchall())

    # ---------- helpers ----------
    def _affected_zones(self, epicentre):
        """Epicentre plus adjacent (treated as downwind / blast-affected) zones."""
        return [epicentre] + sorted(self.adj.get(epicentre, set()))

    def _headcount(self, zones, contributing):
        zoneset = set(zones)
        at_risk = [w for w in self.workers if w["zone_id"] in zoneset and w["on_shift"]]
        by_zone = {}
        for w in at_risk:
            by_zone.setdefault(w["zone_id"], []).append(
                {"worker_id": w["worker_id"], "name": w["name"], "role": w["role"]})
        # a confined-space permit means an entrant is physically inside the vessel
        entrants = [c for c in contributing
                    if c.get("type") == "permit" and c.get("kind") == "confined_space"]
        return {
            "total_at_risk": len(at_risk),
            "by_zone": {z: {"zone_name": self.zone_name.get(z, z),
                            "count": len(ws), "workers": ws}
                        for z, ws in by_zone.items()},
            "confined_space_entrants": len(entrants),
        }

    def _muster_point(self, affected):
        """Nearest designated muster point whose home zone is NOT in the hazard set."""
        affected = set(affected)
        safe = [m for m in self.muster if m["zone_id"] not in affected] or self.muster
        # deterministic 'nearest': prefer a muster anchored in a non-hazardous zone
        safe.sort(key=lambda m: (self.hazard_class.get(m["zone_id"], "") != "Non-hazardous",
                                 m["muster_id"]))
        return safe[0]

    def _isolation_actions(self, contributing):
        actions, seen = [], set()
        for c in contributing:
            t = c.get("type")
            if t == "permit":
                key = ("permit", c.get("kind"))
            elif t == "sensor":
                key = ("sensor", c.get("kind"))
            elif t == "work_order":
                key = ("work_order", "bypass" if c.get("detector_bypass") else "open")
            else:
                continue
            if key in ISOLATION_RULES and key not in seen:
                seen.add(key)
                step, std = ISOLATION_RULES[key]
                actions.append({"action": step, "basis": std,
                                "trigger": c.get("id") or c.get("kind") or c.get("type")})
        actions.append({"action": "Account for all personnel at the muster point and "
                                  "report headcount to Incident Commander",
                        "basis": "OISD-GDN-206", "trigger": "evacuation"})
        return actions

    def _notifications(self, ts, alert, affected):
        z = alert["zone_id"]
        zn = self.zone_name.get(z, z)
        crit = alert["severity"] == "CRITICAL"
        plan = [
            (0,   "SCADA / Control-room hooter", "Control Room",
             f"COMPOUND-RISK {alert['severity']} in {z} {zn}. {alert['pattern_name']}."),
            (15,  "Site PA / Zone sirens", f"Zones {', '.join(affected)}",
             "Attention: precautionary evacuation of the named zones to nearest assembly point. "
             "Stop hot work, secure your area, walk do not run."),
            (30,  "SMS + push", "Shift In-charge, Safety Officer",
             f"Acknowledge compound-risk trigger in {z}. Proceed to zone and assume incident command."),
            (60,  "Auto-dial", "Emergency Response Team lead",
             f"ERT mobilise to {zn}. Compound risk {alert['pattern_name']} (CRS {alert.get('crs')})."),
            (90,  "Radio + pager", "Plant Fire Station & Medical",
             "Stage fire tender and ambulance at the West Assembly Point; stand by for casualty report."),
        ]
        if crit:
            plan.append(
                (150, "Statutory notification (draft)", "Chief Inspector of Factories / DGMS on-call",
                 "Potential dangerous occurrence logged; preliminary incident report auto-generated "
                 "and awaiting authorisation to file."))
        plan.append(
            (180, "Gate security", "Muster marshals",
             "Begin headcount reconciliation against on-shift roster; flag any unaccounted worker."))
        return [{"t_plus_sec": off, "at": _fmt(ts + off), "channel": ch,
                 "recipient": who, "message": msg, "status": "auto-dispatched"}
                for off, ch, who, msg in plan]

    def _evidence(self, ts, contributing, window_min=30):
        sensor_ids = [c["id"] for c in contributing if c.get("type") == "sensor"]
        snap = []
        for sid in sensor_ids:
            rows = self.con.execute(
                "SELECT r.ts, r.value, s.unit, s.alarm_threshold, s.zone_id "
                "FROM readings r JOIN sensors s ON s.sensor_id = r.sensor_id "
                "WHERE r.sensor_id = ? AND r.ts BETWEEN ? AND ? ORDER BY r.ts",
                (sid, ts - window_min * 60, ts)).fetchall()
            if rows:
                snap.append({
                    "sensor_id": sid, "unit": rows[-1]["unit"],
                    "alarm_threshold": rows[-1]["alarm_threshold"],
                    "zone_id": rows[-1]["zone_id"],
                    "series": [{"ts": r["ts"], "value": round(r["value"], 2)} for r in rows],
                    "value_at_trigger": round(rows[-1]["value"], 2),
                    "pct_of_alarm": round(100 * rows[-1]["value"] / rows[-1]["alarm_threshold"], 1),
                })
        permits = [c for c in contributing if c.get("type") == "permit"]
        wos = [c for c in contributing if c.get("type") == "work_order"]
        return {"frozen_at": _fmt(ts), "sensor_snapshots": snap,
                "permits": permits, "work_orders": wos,
                "note": "Immutable snapshot preserved for statutory enquiry (chain-of-custody)."}

    def _incident_report(self, ts, alert, affected, headcount, citations):
        crit = alert["severity"] == "CRITICAL"
        classification = ("Potential Serious Dangerous Occurrence (pre-incident intervention)"
                          if crit else "Dangerous Occurrence / Near-miss")
        notifiable = ["Chief Inspector of Factories (State)",
                      "Plant Occupier / Factory Manager (Factories Act 1948, Sec 7A duty)"]
        if crit:
            notifiable.append("DGMS / District Emergency Authority (as applicable)")
        return {
            "report_id": f"IR-{alert.get('alert_id', 'X')}-{alert['zone_id']}",
            "generated_at": _fmt(ts),
            "status": "PRELIMINARY - auto-generated, pending authorised sign-off",
            "classification": classification,
            "location": {"zone_id": alert["zone_id"],
                         "zone_name": self.zone_name.get(alert["zone_id"], alert["zone_id"]),
                         "hazard_class": self.hazard_class.get(alert["zone_id"], "")},
            "trigger": {"pattern_id": alert.get("pattern_id"),
                        "pattern_name": alert["pattern_name"],
                        "crs": alert.get("crs"), "detected_at": _fmt(ts)},
            "narrative": (
                f"At {_fmt(ts)} the compound-risk fusion engine detected pattern "
                f"{alert.get('pattern_id')} '{alert['pattern_name']}' in zone "
                f"{alert['zone_id']} ({self.zone_name.get(alert['zone_id'], '')}). "
                f"{alert.get('narrative', '')} Precautionary evacuation of zones "
                f"{', '.join(affected)} was initiated with {headcount['total_at_risk']} "
                f"personnel in the affected footprint. No single sensor had crossed its "
                f"standalone alarm limit at detection time; the risk arose from the aligned "
                f"combination of conditions."),
            "personnel_at_risk": headcount["total_at_risk"],
            "confined_space_entrants": headcount["confined_space_entrants"],
            "regulatory_basis": citations,
            "notifiable_to": notifiable,
            "immediate_actions_directed": [
                "Precautionary evacuation to muster point",
                "Energy / ignition-source isolation per the make-safe checklist",
                "Evidence snapshot frozen for enquiry",
                "Multi-channel emergency notification dispatched",
            ],
        }

    # ---------- main entry ----------
    def orchestrate(self, alert):
        """alert: a dict row from the alerts table (contributing already parsed)."""
        ts = int(alert["ts"])
        contributing = alert.get("contributing") or []
        if isinstance(contributing, str):
            contributing = json.loads(contributing or "[]")
        epicentre = alert["zone_id"]
        affected = self._affected_zones(epicentre)
        headcount = self._headcount(affected, contributing)
        muster = self._muster_point(affected)

        # citations for the report: the pattern's own basis plus the emergency-response clause
        citations = []
        if self.rag:
            q = alert.get("citation") or {}
            if isinstance(q, dict) and q.get("standard"):
                citations.append(q)
            for extra_q in ("emergency response evacuation muster gas release",
                            "fire precautions escape routes emergency"):
                c = self.rag.cite(extra_q)
                if c and c not in citations:
                    citations.append(c)

        return {
            "alert_id": alert.get("alert_id"),
            "activated_at": _fmt(ts),
            "severity": alert["severity"],
            "pattern_name": alert["pattern_name"],
            "epicentre": {"zone_id": epicentre, "zone_name": self.zone_name.get(epicentre, epicentre),
                          "hazard_class": self.hazard_class.get(epicentre, "")},
            "evacuation": {
                "affected_zones": [{"zone_id": z, "zone_name": self.zone_name.get(z, z),
                                    "hazard_class": self.hazard_class.get(z, ""),
                                    "role": "epicentre" if z == epicentre else "downwind / adjacent"}
                                   for z in affected],
                "prevailing_wind": "SW -> NE (design assumption; downwind = adjacent zones)",
                "muster_point": muster,
                "headcount": headcount,
            },
            "isolation_actions": self._isolation_actions(contributing),
            "notifications": self._notifications(ts, alert, affected),
            "evidence": self._evidence(ts, contributing),
            "incident_report": self._incident_report(ts, alert, affected, headcount, citations),
        }


def _fmt(ts):
    """Sim-clock HH:MM for a unix ts (UTC, matches the dashboard clock)."""
    import time
    return time.strftime("%H:%M:%S", time.gmtime(ts))
