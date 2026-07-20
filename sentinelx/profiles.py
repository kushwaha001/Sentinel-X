"""Plant Templates - the generality layer.

Sentinel-X is NOT hard-wired to one plant. A *template* is pure data describing a
site: its zones (with geospatial polygons + hazard classification), its sensor
grid, its workforce, its muster points, and a set of labelled compound-risk
scenarios. The SAME fusion engine, RAG, verifier, orchestrator and compliance
agents run on any template unchanged - that is the proof of generality.

To add your own plant: copy one of the dicts below, change the ids/coordinates,
and register it in TEMPLATES. Nothing else changes. (Or ingest a real sensor CSV
with `python -m sentinelx.ingest`, which produces a template automatically.)

Template schema:
  key, name, site, sector, center[lon,lat], zw, zh
  zones   : [(zone_id, name, hazard_class, (cx, cy)), ...]
  sensors : [(sensor_id, zone_id, kind, alarm_threshold, unit, baseline), ...]
             kind in {gas, pressure, temp, flow} so the shared patterns apply
  workers : [(worker_id, name, role, zone_id), ...]
  musters : [(muster_id, name, zone_id, lon, lat, capacity), ...]
  specs   : [scenario dicts]  (onset/critical are minutes-into-shift; ground truth)
"""

# --------------------------------------------------------------------------- #
#  TEMPLATE 1 - Integrated Steel Plant (the Visakhapatnam archetype)
# --------------------------------------------------------------------------- #
STEEL = dict(
    key="steel", name="Integrated Steel Plant", site="Visakhapatnam",
    sector="Iron & Steel", center=[83.204, 17.678], zw=0.0035, zh=0.0032,
    zones=[
        ("Z1", "Coke Oven Battery",        "Hazardous - Zone 1", (83.200, 17.680)),
        ("Z2", "Gas Holder & BF Gas Line", "Hazardous - Zone 0", (83.204, 17.680)),
        ("Z3", "Blast Furnace",            "Hazardous - Zone 1", (83.208, 17.680)),
        ("Z4", "Rolling Mill",             "Non-hazardous",      (83.200, 17.676)),
        ("Z5", "Fuel Tank Farm",           "Hazardous - Zone 0", (83.204, 17.676)),
        ("Z6", "Utilities & Flare",        "Hazardous - Zone 2", (83.208, 17.676)),
    ],
    sensors=[
        ("GS-101", "Z1", "gas",      50.0, "ppm CO",   8.0),
        ("GS-102", "Z2", "gas",      50.0, "ppm CO",  10.0),
        ("GS-103", "Z2", "gas",      45.0, "%LEL CH4", 6.0),
        ("GS-104", "Z5", "gas",      45.0, "%LEL",     5.0),
        ("GS-105", "Z6", "gas",      50.0, "ppm CO",   7.0),
        ("PS-201", "Z2", "pressure", 12.0, "bar",      6.0),
        ("PS-202", "Z5", "pressure", 10.0, "bar",      5.0),
        ("TS-301", "Z1", "temp",    420.0, "degC",   260.0),
        ("TS-302", "Z3", "temp",    480.0, "degC",   310.0),
        ("FS-401", "Z6", "flow",    900.0, "m3/h",   420.0),
        ("GS-106", "Z1", "gas",      50.0, "ppm CO",   9.0),
        ("PS-203", "Z6", "pressure", 11.0, "bar",      5.5),
    ],
    workers=[
        ("W-01", "R. Naidu",     "Coke Oven Operator",       "Z1"),
        ("W-02", "S. Kumar",     "Coke Oven Helper",         "Z1"),
        ("W-03", "A. Rao",       "Gas Line Technician",      "Z2"),
        ("W-04", "M. Das",       "Instrument Technician",    "Z2"),
        ("W-05", "P. Reddy",     "Blast Furnace Operator",   "Z3"),
        ("W-06", "K. Singh",     "Furnace Keeper",           "Z3"),
        ("W-07", "T. Iyer",      "Rolling Mill Operator",    "Z4"),
        ("W-08", "V. Sharma",    "Maintenance Fitter",       "Z4"),
        ("W-09", "B. Patra",     "Tank Farm Operator",       "Z5"),
        ("W-10", "J. Mishra",    "Confined-Space Entrant",   "Z5"),
        ("W-11", "N. Gupta",     "Utilities Operator",       "Z6"),
        ("W-12", "D. Yadav",     "Flare Technician",         "Z6"),
        ("W-13", "L. Fernandes", "Safety Officer (roving)",  "Z4"),
        ("W-14", "H. Chauhan",   "Shift In-charge",          "Z3"),
    ],
    musters=[
        ("MP-1", "West Assembly Point",       "Z4", 83.1975, 17.6735, 60),
        ("MP-2", "South-East Assembly Point", "Z6", 83.2105, 17.6735, 60),
        ("MP-3", "North Gate Muster",         "Z2", 83.2040, 17.6835, 80),
    ],
    specs=[
        dict(scenario_id="S1", pattern_id="P-01", zone_id="Z1", is_hazard=1,
             onset=9 * 60, critical=13 * 60,
             description="Visakhapatnam replay: CO ramp in coke oven battery to 0.65x alarm, "
                         "hot-work permit in adjacent gas-line zone, detector loop bypassed for maintenance.",
             actions=dict(ramp=[("GS-101", 0.65)], permits=[("hot_work", "Z2", -60, +360)],
                          bypass=[("Z1", "GS-106")])),
        dict(scenario_id="S2", pattern_id="P-02", zone_id="Z5", is_hazard=1,
             onset=15 * 60, critical=17 * 60 + 30,
             description="Confined-space entry in tank farm while header pressure trends abnormal.",
             actions=dict(ramp=[("PS-202", 0.62)], permits=[("confined_space", "Z5", -30, +240)])),
        dict(scenario_id="S3", pattern_id="P-05", zone_id="Z2", is_hazard=1,
             onset=4 * 60, critical=7 * 60,
             description="Two gas detectors around gas holder co-trend; one finally crosses alarm at critical time.",
             actions=dict(ramp=[("GS-102", 1.05), ("GS-103", 0.60)])),
        dict(scenario_id="S4", pattern_id="P-04", zone_id="Z6", is_hazard=1,
             onset=19 * 60, critical=20 * 60 + 30,
             description="SIMOPS conflict: hot work and line-breaking permits co-issued around utilities/flare.",
             actions=dict(permits=[("hot_work", "Z6", 0, +180), ("line_breaking", "Z6", +15, +180)],
                          ramp=[("GS-105", 0.48)])),
        dict(scenario_id="S5", pattern_id="P-03", zone_id="Z3", is_hazard=1,
             onset=13 * 60 + 30, critical=14 * 60 + 45,
             description="Blast furnace temp trending during open maintenance order across shift changeover.",
             actions=dict(ramp=[("TS-302", 0.72)], wo=[("Z3", None)], changeover=[("Z3", 14 * 60)])),
        dict(scenario_id="S6", pattern_id=None, zone_id="Z6", is_hazard=0,
             onset=2 * 60, critical=3 * 60,
             description="Benign: two gas detectors drift while BOTH are under open CALIBRATION orders and "
                         "no operational conflict exists - Verifier must downgrade with cited evidence "
                         "(false-positive control demo).",
             actions=dict(ramp=[("GS-105", 0.58), ("GS-104", 0.52)],
                          calib=[("Z6", "GS-105"), ("Z5", "GS-104")])),
    ],
)

# --------------------------------------------------------------------------- #
#  TEMPLATE 2 - Coastal Petroleum Fuels Terminal
# --------------------------------------------------------------------------- #
FUELS = dict(
    key="fuels", name="Petroleum Fuels Terminal", site="Paradip",
    sector="Oil & Gas Storage", center=[86.610, 20.260], zw=0.0035, zh=0.0032,
    zones=[
        ("F1", "Marine Loading Jetty",   "Hazardous - Zone 1", (86.606, 20.262)),
        ("F2", "Product Storage Tanks",  "Hazardous - Zone 0", (86.610, 20.262)),
        ("F3", "Pump House & Manifold",  "Hazardous - Zone 1", (86.610, 20.258)),
        ("F4", "Tank-Truck Gantry",      "Hazardous - Zone 2", (86.606, 20.258)),
        ("F5", "Control Room & Admin",   "Non-hazardous",      (86.614, 20.260)),
    ],
    sensors=[
        ("GS-201", "F1", "gas",      45.0, "%LEL",    6.0),
        ("GS-202", "F2", "gas",      45.0, "%LEL",    7.0),
        ("GS-203", "F2", "gas",      40.0, "ppm HC",  8.0),
        ("GS-204", "F3", "gas",      45.0, "%LEL",    6.0),
        ("GS-205", "F4", "gas",      50.0, "ppm HC",  7.0),
        ("PS-301", "F3", "pressure", 12.0, "bar",     6.0),
        ("PS-302", "F2", "pressure", 10.0, "bar",     5.0),
        ("PS-303", "F1", "pressure", 11.0, "bar",     5.5),
        ("TS-401", "F2", "temp",     80.0, "degC",   42.0),
        ("FS-501", "F1", "flow",    900.0, "m3/h",   420.0),
    ],
    workers=[
        ("FW-01", "K. Behera",  "Jetty Operator",           "F1"),
        ("FW-02", "S. Sahoo",   "Loading Master",           "F1"),
        ("FW-03", "R. Jena",    "Tank Farm Operator",       "F2"),
        ("FW-04", "M. Pradhan", "Gauger",                   "F2"),
        ("FW-05", "A. Nayak",   "Pump House Technician",    "F3"),
        ("FW-06", "P. Mohanty", "Manifold Operator",        "F3"),
        ("FW-07", "T. Das",     "Gantry Operator",          "F4"),
        ("FW-08", "V. Rout",    "Loading Bay Attendant",    "F4"),
        ("FW-09", "L. Swain",   "Confined-Space Entrant",   "F3"),
        ("FW-10", "H. Barik",   "Shift In-charge",          "F5"),
        ("FW-11", "D. Sethi",   "Safety Officer (roving)",  "F5"),
    ],
    musters=[
        ("FMP-1", "Control-Room Assembly", "F5", 86.6165, 20.2600, 60),
        ("FMP-2", "North Gate Muster",     "F2", 86.6080, 20.2648, 60),
        ("FMP-3", "East Assembly Point",   "F5", 86.6160, 20.2572, 60),
    ],
    specs=[
        dict(scenario_id="FS1", pattern_id="P-01", zone_id="F1", is_hazard=1,
             onset=9 * 60, critical=12 * 60 + 30,
             description="Hydrocarbon vapour rising at the marine jetty to 0.66x LEL alarm, hot-work permit "
                         "in the adjacent tank area, and a jetty gas detector bypassed for maintenance.",
             actions=dict(ramp=[("GS-201", 0.66)], permits=[("hot_work", "F2", -60, +300)],
                          bypass=[("F1", "PS-303")])),
        dict(scenario_id="FS2", pattern_id="P-02", zone_id="F3", is_hazard=1,
             onset=15 * 60, critical=17 * 60,
             description="Confined-space entry into a pump-house sump while manifold header pressure trends abnormal.",
             actions=dict(ramp=[("PS-301", 0.62)], permits=[("confined_space", "F3", -30, +240)])),
        dict(scenario_id="FS3", pattern_id="P-05", zone_id="F2", is_hazard=1,
             onset=4 * 60, critical=7 * 60,
             description="Two tank-farm gas detectors co-trend; one crosses %LEL alarm at critical time.",
             actions=dict(ramp=[("GS-202", 1.05), ("GS-203", 0.60)])),
        dict(scenario_id="FS4", pattern_id="P-04", zone_id="F2", is_hazard=1,
             onset=19 * 60, critical=20 * 60 + 30,
             description="SIMOPS: hot-work and line-breaking permits co-issued on the tank-farm manifold.",
             actions=dict(permits=[("hot_work", "F2", 0, +180), ("line_breaking", "F2", +15, +180)],
                          ramp=[("GS-202", 0.47)])),
        dict(scenario_id="FS5", pattern_id="P-03", zone_id="F2", is_hazard=1,
             onset=13 * 60, critical=14 * 60 + 30,
             description="Tank skin-temperature trending during an open tank-cleaning order across shift changeover.",
             actions=dict(ramp=[("TS-401", 0.74)], wo=[("F2", None)], changeover=[("F2", 14 * 60)])),
        dict(scenario_id="FS6", pattern_id=None, zone_id="F4", is_hazard=0,
             onset=2 * 60, critical=3 * 60,
             description="Benign: gantry and pump-house detectors drift while BOTH are under open calibration "
                         "orders - Verifier downgrades with cited evidence (false-positive control).",
             actions=dict(ramp=[("GS-205", 0.58), ("GS-204", 0.52)],
                          calib=[("F4", "GS-205"), ("F3", "GS-204")])),
    ],
)

# --------------------------------------------------------------------------- #
#  TEMPLATE 3 - Bulk Chemical / Specialty Plant
# --------------------------------------------------------------------------- #
CHEMICAL = dict(
    key="chemical", name="Bulk Chemical Plant", site="Dahej",
    sector="Chemicals", center=[72.580, 21.700], zw=0.0035, zh=0.0032,
    zones=[
        ("C1", "Reactor Hall A",       "Hazardous - Zone 1", (72.576, 21.702)),
        ("C2", "Solvent Storage",      "Hazardous - Zone 0", (72.580, 21.702)),
        ("C3", "Distillation Column",  "Hazardous - Zone 1", (72.584, 21.702)),
        ("C4", "Drum Filling & Pack",  "Hazardous - Zone 2", (72.576, 21.698)),
        ("C5", "Utilities & Boiler",   "Hazardous - Zone 2", (72.580, 21.698)),
        ("C6", "QC Lab & Control",     "Non-hazardous",      (72.584, 21.698)),
    ],
    sensors=[
        ("GS-301", "C1", "gas",      45.0, "%LEL",     6.0),
        ("GS-302", "C2", "gas",      45.0, "%LEL VOC", 6.0),
        ("GS-303", "C2", "gas",      40.0, "ppm VOC",  7.0),
        ("GS-304", "C3", "gas",      45.0, "%LEL",     6.0),
        ("GS-305", "C5", "gas",      50.0, "ppm CO",   7.0),
        ("GS-306", "C4", "gas",      50.0, "ppm VOC",  7.0),
        ("PS-401", "C3", "pressure", 12.0, "bar",      6.0),
        ("PS-402", "C1", "pressure", 10.0, "bar",      5.0),
        ("TS-501", "C1", "temp",    180.0, "degC",    92.0),
        ("TS-502", "C3", "temp",    160.0, "degC",    82.0),
        ("FS-601", "C5", "flow",    800.0, "m3/h",   380.0),
    ],
    workers=[
        ("CW-01", "R. Shah",     "Reactor Operator",         "C1"),
        ("CW-02", "S. Patel",    "Panel Operator",           "C1"),
        ("CW-03", "A. Desai",    "Solvent Yard Operator",    "C2"),
        ("CW-04", "M. Joshi",    "Gauger",                   "C2"),
        ("CW-05", "P. Mehta",    "Column Operator",          "C3"),
        ("CW-06", "K. Vyas",     "Field Technician",         "C3"),
        ("CW-07", "T. Rana",     "Packing Operator",         "C4"),
        ("CW-08", "V. Solanki",  "Drum-Fill Attendant",      "C4"),
        ("CW-09", "L. Chauhan",  "Confined-Space Entrant",   "C3"),
        ("CW-10", "H. Trivedi",  "Boiler Operator",          "C5"),
        ("CW-11", "D. Bhatt",    "Shift In-charge",          "C6"),
        ("CW-12", "N. Pandya",   "Safety Officer (roving)",  "C6"),
    ],
    musters=[
        ("CMP-1", "Lab Assembly Point", "C6", 72.5865, 21.6975, 60),
        ("CMP-2", "North Gate Muster",  "C2", 72.5800, 21.7048, 60),
        ("CMP-3", "West Assembly Point","C4", 72.5715, 21.6975, 60),
    ],
    specs=[
        dict(scenario_id="CS1", pattern_id="P-01", zone_id="C1", is_hazard=1,
             onset=9 * 60, critical=12 * 60 + 30,
             description="Solvent vapour rising in Reactor Hall A to 0.66x LEL, hot-work permit in the "
                         "adjacent solvent-storage zone, and a hall gas detector bypassed for maintenance.",
             actions=dict(ramp=[("GS-301", 0.66)], permits=[("hot_work", "C2", -60, +300)],
                          bypass=[("C1", "PS-402")])),
        dict(scenario_id="CS2", pattern_id="P-02", zone_id="C3", is_hazard=1,
             onset=15 * 60, critical=17 * 60,
             description="Confined-space entry into a distillation column base while column pressure trends abnormal.",
             actions=dict(ramp=[("PS-401", 0.62)], permits=[("confined_space", "C3", -30, +240)])),
        dict(scenario_id="CS3", pattern_id="P-05", zone_id="C2", is_hazard=1,
             onset=4 * 60, critical=7 * 60,
             description="Two solvent-storage VOC detectors co-trend; one crosses alarm at critical time.",
             actions=dict(ramp=[("GS-302", 1.05), ("GS-303", 0.60)])),
        dict(scenario_id="CS4", pattern_id="P-04", zone_id="C2", is_hazard=1,
             onset=19 * 60, critical=20 * 60 + 30,
             description="SIMOPS: hot-work and line-breaking permits co-issued around the solvent transfer line.",
             actions=dict(permits=[("hot_work", "C2", 0, +180), ("line_breaking", "C2", +15, +180)],
                          ramp=[("GS-303", 0.47)])),
        dict(scenario_id="CS5", pattern_id="P-03", zone_id="C1", is_hazard=1,
             onset=13 * 60, critical=14 * 60 + 30,
             description="Reactor temperature trending during an open maintenance order across shift changeover.",
             actions=dict(ramp=[("TS-501", 0.74)], wo=[("C1", None)], changeover=[("C1", 14 * 60)])),
        dict(scenario_id="CS6", pattern_id=None, zone_id="C4", is_hazard=0,
             onset=2 * 60, critical=3 * 60,
             description="Benign: packing and column detectors drift while BOTH are under open calibration "
                         "orders - Verifier downgrades with cited evidence (false-positive control).",
             actions=dict(ramp=[("GS-306", 0.58), ("GS-304", 0.52)],
                          calib=[("C4", "GS-306"), ("C3", "GS-304")])),
    ],
)

import json as _json
from pathlib import Path as _Path

TEMPLATES_DIR = _Path(__file__).resolve().parent.parent / "templates"
_REQUIRED = ("key", "name", "site", "sector", "center", "zw", "zh",
             "zones", "sensors", "workers", "musters", "specs")


def _load_custom_templates():
    """Users drop a JSON file in templates/ and it becomes a first-class plant.

    The JSON mirrors the dict schema above (lists instead of tuples). Invalid
    files are skipped with a warning, never crash the platform.
    """
    out = {}
    if not TEMPLATES_DIR.exists():
        return out
    for f in sorted(TEMPLATES_DIR.glob("*.json")):
        try:
            t = _json.loads(f.read_text(encoding="utf-8"))
            missing = [k for k in _REQUIRED if k not in t]
            if missing:
                print(f"[profiles] skipping {f.name}: missing keys {missing}")
                continue
            t["custom"] = True
            out[t["key"]] = t
        except Exception as e:
            print(f"[profiles] skipping {f.name}: {e.__class__.__name__}: {e}")
    return out


TEMPLATES = {t["key"]: t for t in (STEEL, FUELS, CHEMICAL)}
TEMPLATES.update(_load_custom_templates())
DEFAULT_TEMPLATE = "steel"


def get_template(key):
    if key not in TEMPLATES:
        raise KeyError(f"unknown template '{key}'. Available: {', '.join(TEMPLATES)}")
    return TEMPLATES[key]


def template_index():
    """Lightweight list for the UI picker / API."""
    return [{"key": t["key"], "name": t["name"], "site": t["site"],
             "sector": t["sector"], "zones": len(t["zones"]),
             "sensors": len(t["sensors"]), "scenarios": len(t["specs"])}
            for t in TEMPLATES.values()]
