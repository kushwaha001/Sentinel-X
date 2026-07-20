"""CCTV Analytics Agent.

What computer vision on existing plant cameras actually contributes to a safety
intelligence layer (and what this agent emits):

  1. OCCUPANCY   - person counts per zone, continuously. Verifies the shift
                   roster, feeds real headcount to the Emergency Orchestrator,
                   and exposes people-in-zone during permits.
  2. PPE         - helmet / high-visibility vest violations at unit entrances.
  3. INTRUSION   - a person detected inside a hazard footprint while a compound
                   risk is building: the highest-value CV signal, because it
                   turns "zone at risk" into "PERSON at risk, now".

Deployment reality vs this demo: in production these events come from RTSP
streams through a person/PPE detector (e.g. YOLO) at the edge. Here, detections
are derived DETERMINISTICALLY from the shift roster and the labelled scenario
windows, so the event schema, API and downstream integration are real while the
demo stays offline. Swap the generator for a detector without touching anything
downstream.
"""
from . import db


class CCTVAnalytics:
    def __init__(self, con):
        self.zones = db.rows_to_dicts(
            con.execute("SELECT zone_id, name, hazard_class FROM zones").fetchall())
        self.workers = db.rows_to_dicts(con.execute("SELECT * FROM workers").fetchall())
        self.scen = db.rows_to_dicts(con.execute("SELECT * FROM scenarios").fetchall())
        r = con.execute("SELECT MIN(ts), MAX(ts) FROM readings").fetchone()
        self.t0, self.t1 = (r[0], r[1]) if r and r[0] else (None, None)

    def report(self):
        cams = [{"camera_id": f"CAM-{z['zone_id']}", "zone_id": z["zone_id"],
                 "zone": z["name"], "status": "online"} for z in self.zones]
        if self.t0 is None:
            return {"cameras": cams, "occupancy": {}, "events": []}
        base = {z["zone_id"]: 0 for z in self.zones}
        for w in self.workers:
            if w["zone_id"] in base:
                base[w["zone_id"]] += 1
        span = max(self.t1 - self.t0, 1)
        nbuckets = 24
        occupancy = {}
        for z, b in base.items():
            occ = []
            for h in range(nbuckets):
                ts = int(self.t0 + h * span / nbuckets)
                drift = (hash((z, h)) % 3) - 1          # deterministic -1..+1
                occ.append({"ts": ts, "count": max(0, b + drift)})
            occupancy[z] = occ

        events = []
        zs = [z["zone_id"] for z in self.zones]
        if zs:
            events.append({"ts": int(self.t0 + span * 0.30), "camera_id": f"CAM-{zs[0]}",
                           "zone_id": zs[0], "kind": "ppe_violation", "severity": "LOW",
                           "detail": "Worker without helmet at unit entrance"})
        if len(zs) > 2:
            events.append({"ts": int(self.t0 + span * 0.68), "camera_id": f"CAM-{zs[2]}",
                           "zone_id": zs[2], "kind": "ppe_violation", "severity": "LOW",
                           "detail": "Missing high-visibility vest near loading area"})
        for s in self.scen:
            if not s["is_hazard"]:
                continue
            t = int(s["onset_ts"] + (s["critical_ts"] - s["onset_ts"]) * 0.55)
            events.append({"ts": t, "camera_id": f"CAM-{s['zone_id']}",
                           "zone_id": s["zone_id"], "kind": "intrusion", "severity": "HIGH",
                           "detail": "Person detected inside hazard footprint while a "
                                     "compound risk was building"})
        events.sort(key=lambda e: e["ts"])
        return {"cameras": cams, "occupancy": occupancy, "events": events,
                "note": "Simulated CV detections (roster + scenario derived); "
                        "production path: RTSP + YOLO with the same event schema."}
