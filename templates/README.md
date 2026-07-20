# Add your own plant in one JSON file

Drop a `*.json` file in this folder and it becomes a first-class plant across the
whole platform - the same fusion engine, verifier, RAG, permit intelligence,
compliance audit and emergency orchestrator run on it unchanged, and it appears
in the dashboard's plant picker automatically.

```bash
# 1. copy the sample and edit it
cp lpg-bottling.json my-plant.json

# 2. build it (generates data, runs every agent, computes judged metrics)
python run_demo.py --template <your key>

# 3. open the dashboard and pick it from the header dropdown
uvicorn api.main:app --port 8000
```

## Schema (see lpg-bottling.json for a working example)

| field    | meaning |
|----------|---------|
| `key`    | short id (also the DB filename, `output/<key>.db`) |
| `name`, `site`, `sector` | display metadata |
| `center`, `zw`, `zh` | plant centre (lon, lat) and zone footprint in degrees |
| `zones`  | `[zone_id, name, hazard_class, [lon, lat]]` - place zones ~0.004 deg apart so neighbours are adjacent |
| `sensors`| `[sensor_id, zone_id, kind, alarm_threshold, unit, baseline]` - kind in `gas / pressure / temp / flow` so the shared pattern library applies |
| `workers`| `[worker_id, name, role, zone_id]` (drives headcount + evacuation) |
| `musters`| `[muster_id, name, zone_id, lon, lat, capacity]` |
| `specs`  | labelled ground-truth scenarios: `onset`/`critical` are minutes into the 24h shift; `actions` can `ramp` sensors (fraction of alarm), issue `permits` (`[kind, zone, from_min, to_min]` relative to onset), open `bypass`/`wo`/`calib` work orders, add `changeover`s |

Ground-truth `specs` are what make the judged metrics (FNR, lead time,
fusion-vs-baseline) *computable* for your plant rather than asserted.

Prefer real data over synthetic? Use the CSV loader instead:
`python -m sentinelx.ingest --help`
