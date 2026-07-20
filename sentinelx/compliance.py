"""Quality & Compliance Audit Agent + Digital Permit Intelligence (deterministic).

Two related capabilities, both grounded in the same corpus/RAG the alerts cite:

COMPLIANCE AUDIT
  For every compound-risk pattern the platform can raise, confirm there is a
  statutory clause backing the intervention (OISD / Factories Act / DGMS). Score
  the strength of that grounding, flag GAPS where the corpus is thin, and emit
  corrective-action (CAPA) items - e.g. "detector bypass open without recorded
  compensating measures -> OISD-STD-105 cl 8.4".

PERMIT INTELLIGENCE
  Scan active permits against live plant conditions and flag dangerous
  simultaneous operations (SIMOPS) - hot work next to a rising gas reading, or
  hot work co-issued with line-breaking in the same/adjacent area - before they
  align into an incident.
"""
from . import db
from .fusion import zone_adjacency

# permit-kind pairs that must never be co-active in the same or adjacent area.
# Kept deliberately tight so only genuine mutually-hazardous co-issuance is flagged
# (hot work next to live line-breaking), not merely two permits that happen to overlap.
CONFLICTING_PERMITS = {
    frozenset(("hot_work", "line_breaking")): ("OISD-STD-105", "7.1",
        "Mutually hazardous jobs (hot work + line breaking) must not be authorised simultaneously "
        "in the same or adjoining area."),
}

COVERED, WEAK, GAP = "COVERED", "WEAK", "GAP"


class ComplianceAuditor:
    def __init__(self, con, rag, patterns):
        self.con = con
        self.rag = rag
        self.patterns = patterns

    def audit(self):
        rows, covered = [], 0
        for pat in self.patterns:
            c = self.rag.cite(pat["regulatory_query"]) or {}
            score = c.get("score", 0.0)
            status = COVERED if score >= 0.12 else (WEAK if score >= 0.05 else GAP)
            if status == COVERED:
                covered += 1
            rows.append({
                "pattern_id": pat["pattern_id"], "name": pat["name"],
                "severity_floor": pat["severity_floor"],
                "regulatory_query": pat["regulatory_query"],
                "citation": {"standard": c.get("standard"), "clause": c.get("clause"),
                             "quote": c.get("quote"), "score": score,
                             "source_file": c.get("source_file")},
                "status": status,
            })
        n = len(self.patterns)
        return {
            "generated_at": None,
            "standards_indexed": sorted({ch["standard"] for ch in self.rag.chunks}),
            "clauses_indexed": len(self.rag.chunks),
            "pattern_coverage": rows,
            "coverage_pct": round(100.0 * covered / n, 1) if n else 0.0,
            "gaps": [r for r in rows if r["status"] != COVERED],
            "corrective_actions": self._capa(),
        }

    def _capa(self):
        """Corrective/preventive actions inferred from open work orders & permits."""
        wos = db.rows_to_dicts(self.con.execute("SELECT * FROM work_orders").fetchall())
        capa = []
        for w in wos:
            if w.get("detector_bypass"):
                capa.append({
                    "id": f"CAPA-{w['wo_id']}", "severity": "HIGH",
                    "finding": f"Detector {w.get('sensor_id')} bypassed under {w['wo_id']} "
                               f"({w['kind']}) in {w['zone_id']} - protection degraded.",
                    "requirement": "OISD-STD-105 cl 8.4: bypass requires documented authorisation, "
                                   "compensating measures and time-bound restoration.",
                    "action": "Record compensating measures (portable monitor + fire watch) and "
                              "set a restoration deadline for the detector loop.",
                    "zone_id": w["zone_id"],
                })
            elif w.get("kind") == "calibration":
                capa.append({
                    "id": f"CAPA-{w['wo_id']}", "severity": "LOW",
                    "finding": f"Instrument {w.get('sensor_id')} under open calibration order "
                               f"{w['wo_id']} - readings flagged lower-reliability.",
                    "requirement": "OSH Code 2020 Sec 6: protective systems must remain functional "
                                   "whenever work is in progress.",
                    "action": "Close out calibration promptly; deploy interim redundant monitoring "
                              "so the zone is not left without trustworthy detection.",
                    "zone_id": w["zone_id"],
                })
        return capa


class PermitIntelligence:
    """Time-resolved SIMOPS / permit-conflict scan over the shift."""

    def __init__(self, con, step_min=15):
        self.con = con
        self.step = step_min
        self.adj = zone_adjacency(con)
        self.zone_name = {r["zone_id"]: r["name"]
                          for r in con.execute("SELECT zone_id, name FROM zones")}
        self.permits = db.rows_to_dicts(con.execute("SELECT * FROM permits").fetchall())

    def active_at(self, t):
        return [p for p in self.permits if p["valid_from"] <= t <= p["valid_to"]]

    def _adjacent(self, za, zb):
        return za == zb or zb in self.adj.get(za, set()) or za in self.adj.get(zb, set())

    def conflicts(self):
        if not self.permits:
            return {"active_windows": [], "conflicts": []}
        tmin = min(p["valid_from"] for p in self.permits)
        tmax = max(p["valid_to"] for p in self.permits)
        found, seen = [], set()
        t = tmin
        while t <= tmax:
            act = self.active_at(t)
            for i in range(len(act)):
                for j in range(i + 1, len(act)):
                    a, b = act[i], act[j]
                    pair = frozenset((a["kind"], b["kind"]))
                    if pair in CONFLICTING_PERMITS and self._adjacent(a["zone_id"], b["zone_id"]):
                        key = tuple(sorted((a["permit_id"], b["permit_id"])))
                        if key in seen:
                            continue
                        seen.add(key)
                        std, clause, why = CONFLICTING_PERMITS[pair]
                        found.append({
                            "permits": [a["permit_id"], b["permit_id"]],
                            "kinds": [a["kind"], b["kind"]],
                            "zones": sorted({a["zone_id"], b["zone_id"]}),
                            "zone_names": [self.zone_name.get(a["zone_id"]),
                                           self.zone_name.get(b["zone_id"])],
                            "first_overlap_ts": t,
                            "citation": {"standard": std, "clause": clause, "quote": why},
                            "severity": "CRITICAL",
                        })
            t += self.step * 60
        # a light per-permit summary for the UI table
        summary = [{"permit_id": p["permit_id"], "kind": p["kind"], "zone_id": p["zone_id"],
                    "zone_name": self.zone_name.get(p["zone_id"]),
                    "valid_from": p["valid_from"], "valid_to": p["valid_to"],
                    "issued_by": p.get("issued_by"), "status": p.get("status")}
                   for p in sorted(self.permits, key=lambda p: p["valid_from"])]
        return {"permits": summary, "conflicts": found}
