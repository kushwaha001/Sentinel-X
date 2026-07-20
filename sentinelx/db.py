"""SQLite storage layer. Swap for Postgres/TimescaleDB via docker-compose when scaling (see README)."""
import sqlite3
import json
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "output"
DB_PATH = OUT_DIR / "sentinelx.db"


def path_for(plant=None):
    """DB file for a plant template. None/'steel'/'default' -> the default db."""
    if not plant or plant in ("steel", "default"):
        return DB_PATH
    return OUT_DIR / f"{plant}.db"


def metrics_path_for(plant=None):
    """metrics.json file for a plant template."""
    if not plant or plant in ("steel", "default"):
        return OUT_DIR / "metrics.json"
    return OUT_DIR / f"{plant}.metrics.json"


SCHEMA = """
CREATE TABLE IF NOT EXISTS plant_meta (
    key TEXT PRIMARY KEY, value TEXT
);
CREATE TABLE IF NOT EXISTS zones (
    zone_id TEXT PRIMARY KEY, name TEXT, hazard_class TEXT, geojson TEXT
);
CREATE TABLE IF NOT EXISTS sensors (
    sensor_id TEXT PRIMARY KEY, zone_id TEXT, kind TEXT,
    alarm_threshold REAL, unit TEXT, status TEXT DEFAULT 'active'
);
CREATE TABLE IF NOT EXISTS readings (
    ts INTEGER, sensor_id TEXT, value REAL
);
CREATE INDEX IF NOT EXISTS idx_readings ON readings (sensor_id, ts);
CREATE TABLE IF NOT EXISTS permits (
    permit_id TEXT PRIMARY KEY, kind TEXT, zone_id TEXT,
    valid_from INTEGER, valid_to INTEGER, status TEXT, issued_by TEXT
);
CREATE TABLE IF NOT EXISTS work_orders (
    wo_id TEXT PRIMARY KEY, zone_id TEXT, sensor_id TEXT, kind TEXT,
    status TEXT, detector_bypass INTEGER, opened_at INTEGER, closed_at INTEGER
);
CREATE TABLE IF NOT EXISTS shift_changeovers (
    zone_id TEXT, changeover_ts INTEGER
);
CREATE TABLE IF NOT EXISTS scenarios (
    scenario_id TEXT PRIMARY KEY, pattern_id TEXT, zone_id TEXT,
    onset_ts INTEGER, critical_ts INTEGER, is_hazard INTEGER, description TEXT
);
CREATE TABLE IF NOT EXISTS workers (
    worker_id TEXT PRIMARY KEY, name TEXT, role TEXT, zone_id TEXT,
    on_shift INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS muster_points (
    muster_id TEXT PRIMARY KEY, name TEXT, zone_id TEXT, lon REAL, lat REAL, capacity INTEGER
);
CREATE TABLE IF NOT EXISTS alerts (
    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER, engine TEXT, pattern_id TEXT, pattern_name TEXT,
    zone_id TEXT, severity TEXT, crs REAL,
    contributing TEXT, counterfactual TEXT, citation TEXT,
    verifier TEXT, narrative TEXT
);
"""


def connect(db_path=None):
    path = Path(db_path) if db_path else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    return con


def init(con):
    con.executescript(SCHEMA)
    con.commit()


def reset(con):
    for t in ["zones", "sensors", "readings", "permits", "work_orders",
              "shift_changeovers", "scenarios", "alerts", "workers", "muster_points",
              "plant_meta"]:
        con.execute(f"DROP TABLE IF EXISTS {t}")
    con.commit()
    init(con)


def rows_to_dicts(rows):
    out = []
    for r in rows:
        d = dict(r)
        for k, v in d.items():
            if isinstance(v, str) and v[:1] in "[{":
                try:
                    d[k] = json.loads(v)
                except (json.JSONDecodeError, ValueError):
                    pass
        out.append(d)
    return out
