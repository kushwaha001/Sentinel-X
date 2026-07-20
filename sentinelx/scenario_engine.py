"""Scenario Engine: the digital-twin test harness (template-driven).

Generates a synthetic-but-realistic 24h of plant operations for ANY registered
plant template (see profiles.py):
  - plant layout (zones, GeoJSON polygons, hazard classification)
  - sensors with per-minute readings (diurnal drift + noise)
  - workers, muster points, permits, work orders, shift changeovers
  - labelled compound-risk scenarios with KNOWN onset/critical timestamps

Known injection timestamps are the ground truth that makes every judged metric
(lead time, FNR, fusion-vs-baseline) computable, not asserted. The engine itself
is plant-agnostic - swap the template and every downstream agent works unchanged.
Deterministic seed => reproducible demo.
"""
import json
import numpy as np

from . import db
from .profiles import get_template, DEFAULT_TEMPLATE

SEED = 42
MINUTES = 24 * 60          # 24h timeline @ 1-min resolution
T0 = 1_753_000_000         # epoch anchor (arbitrary, stable)


def zone_polygon(cx, cy, zw, zh):
    x0, y0, x1, y1 = cx - zw / 2, cy - zh / 2, cx + zw / 2, cy + zh / 2
    return {"type": "Polygon",
            "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}


def ts(minute):
    return T0 + minute * 60


def generate(con, minutes=MINUTES, seed=SEED, template=DEFAULT_TEMPLATE):
    """Populate `con` with a full 24h twin of the named plant template.

    All ramps stay SUB-THRESHOLD except one per template that crosses its alarm
    at critical time - that lets the single-sensor baseline fire late (rather than
    never) on one case, which reads as more honest than a strawman baseline.
    """
    tpl = get_template(template) if isinstance(template, str) else template
    zones, sensors = tpl["zones"], tpl["sensors"]
    workers, musters = tpl["workers"], tpl["musters"]
    specs, zw, zh = tpl["specs"], tpl["zw"], tpl["zh"]

    rng = np.random.default_rng(seed)
    db.reset(con)

    for key, val in (("template", tpl["key"]), ("name", tpl["name"]),
                     ("site", tpl["site"]), ("sector", tpl["sector"])):
        con.execute("INSERT INTO plant_meta VALUES (?,?)", (key, val))
    for zid, name, hclass, (cx, cy) in zones:
        con.execute("INSERT INTO zones VALUES (?,?,?,?)",
                    (zid, name, hclass, json.dumps(zone_polygon(cx, cy, zw, zh))))
    for sid, zid, kind, thr, unit, _ in sensors:
        con.execute("INSERT INTO sensors VALUES (?,?,?,?,?,?)",
                    (sid, zid, kind, thr, unit, "active"))
    for wid, name, role, zid in workers:
        con.execute("INSERT INTO workers VALUES (?,?,?,?,?)", (wid, name, role, zid, 1))
    for mid, name, zid, lon, lat, cap in musters:
        con.execute("INSERT INTO muster_points VALUES (?,?,?,?,?,?)",
                    (mid, name, zid, lon, lat, cap))

    # --- base signals: baseline + diurnal sinusoid + smoothed noise ---
    t = np.arange(minutes)
    series = {}
    for sid, zid, kind, thr, unit, base in sensors:
        diurnal = 0.04 * base * np.sin(2 * np.pi * (t / 1440.0) + rng.uniform(0, 6.28))
        noise = rng.normal(0, 0.02 * base, minutes)
        noise = np.convolve(noise, np.ones(5) / 5, mode="same")
        series[sid] = base + diurnal + noise

    thr_map = {s[0]: s[3] for s in sensors}
    base_map = {s[0]: s[5] for s in sensors}

    for sp in specs:
        a = sp["actions"]
        for sid, frac in a.get("ramp", []):
            onset, crit = sp["onset"], sp["critical"]
            target = frac * thr_map[sid]
            delta = target - base_map[sid]
            seg = np.linspace(0, 1, max(crit - onset, 1)) ** 1.3  # accelerating ramp
            series[sid][onset:crit] += delta * seg
            hold_end = min(crit + 60, minutes)                   # hold 1h at peak
            series[sid][crit:hold_end] += delta
            decay_end = min(hold_end + 120, minutes)             # decay over 2h
            n_dec = decay_end - hold_end
            if n_dec > 0:
                series[sid][hold_end:decay_end] += delta * np.linspace(1, 0, n_dec)
        for kind, zid, off_from, off_to in a.get("permits", []):
            pid = f"PTW-{rng.integers(4000, 5000)}"
            con.execute("INSERT INTO permits VALUES (?,?,?,?,?,?,?)",
                        (pid, kind, zid, ts(sp["onset"] + off_from), ts(sp["onset"] + off_to),
                         "active", "shift-in-charge"))
        for zid, sid in a.get("bypass", []):
            con.execute("INSERT INTO work_orders VALUES (?,?,?,?,?,?,?,?)",
                        (f"WO-{rng.integers(300, 400)}", zid, sid, "detector_maintenance",
                         "open", 1, ts(sp["onset"] - 120), ts(sp["critical"] + 120)))
        for zid, sid in a.get("wo", []):
            con.execute("INSERT INTO work_orders VALUES (?,?,?,?,?,?,?,?)",
                        (f"WO-{rng.integers(400, 500)}", zid, sid, "mechanical",
                         "open", 0, ts(sp["onset"] - 60), ts(sp["critical"] + 180)))
        for zid, sid in a.get("calib", []):
            con.execute("INSERT INTO work_orders VALUES (?,?,?,?,?,?,?,?)",
                        (f"WO-{rng.integers(500, 600)}", zid, sid, "calibration",
                         "open", 0, ts(sp["onset"] - 180), ts(sp["critical"] + 360)))
        for zid, minute in a.get("changeover", []):
            con.execute("INSERT INTO shift_changeovers VALUES (?,?)", (zid, ts(minute)))
        con.execute("INSERT INTO scenarios VALUES (?,?,?,?,?,?,?)",
                    (sp["scenario_id"], sp["pattern_id"], sp["zone_id"],
                     ts(sp["onset"]), ts(sp["critical"]), sp["is_hazard"], sp["description"]))

    # routine changeovers at 06:00 / 14:00 / 22:00 for every zone
    for zid, *_ in zones:
        for m in (6 * 60, 14 * 60, 22 * 60):
            con.execute("INSERT INTO shift_changeovers VALUES (?,?)", (zid, ts(m)))

    rows = []
    for sid in series:
        vals = np.maximum(series[sid], 0)
        rows.extend((ts(int(m)), sid, float(round(vals[m], 3))) for m in range(minutes))
    con.executemany("INSERT INTO readings VALUES (?,?,?)", rows)
    con.commit()
    print(f"[scenario_engine] template '{tpl['key']}' ({tpl['name']}, {tpl['site']}): "
          f"{len(sensors)} sensors x {minutes} min, {len(specs)} labelled scenarios (seed={seed}).")
    return specs
