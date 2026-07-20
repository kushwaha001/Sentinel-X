"""Adversarial Verifier Agent - burden-of-proof asymmetry.

The Verifier may downgrade an alert ONLY by producing cited evidence
(e.g., an open calibration order on every contributing sensor). If it cannot
cite evidence, the alert stands. Silencing requires proof; alerting does not.
This controls false positives without ever buying them with false negatives.
"""


class Verifier:
    def review(self, engine, t, contributing, crs):
        sensor_ids = [c["id"] for c in contributing if c["type"] == "sensor"]
        non_sensor = [c for c in contributing if c["type"] in ("permit", "work_order")
                      and not c.get("detector_bypass")]
        evidence = []
        for sid in sensor_ids:
            wos = [w for w in engine.wos
                   if w["sensor_id"] == sid and w["kind"] == "calibration"
                   and w["opened_at"] <= t and (w["closed_at"] is None or w["closed_at"] > t)]
            if wos:
                evidence.append({"sensor_id": sid, "wo_id": wos[0]["wo_id"],
                                 "reason": "open calibration order - reading reliability degraded"})
        # Downgrade only if EVERY contributing sensor is under calibration AND
        # there is no independent permit-conflict corroboration.
        if sensor_ids and len(evidence) == len(sensor_ids) and not non_sensor:
            return {"verdict": "DOWNGRADED", "evidence": evidence,
                    "argument": "All contributing sensor signals originate from instruments "
                                "under open calibration orders and no independent operational "
                                "conflict corroborates the risk. Downgraded to ADVISORY; "
                                "calibration closure required to clear."}
        return {"verdict": "ENDORSED", "evidence": evidence,
                "argument": "No evidence sufficient to rebut the compound condition."}
