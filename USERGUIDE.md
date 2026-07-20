# Sentinel-X User Guide

The in-app version of this guide lives in the dashboard's "User Guide" tab.

## Start
```
.venv\Scripts\activate
python run_demo.py            # builds every plant template
uvicorn api.main:app --port 8000
```
Open http://localhost:8000. Pick a plant from the sidebar dropdown. Theme toggle is under it.

## Tabs
- **Plant Twin**: live animated floor plan. Gauges show each department's worst sensor as % of alarm.
  Press Play (1x / 2x / 4x / 10x) to replay the shift. Incidents show fire, smoke, gas drift,
  at-risk workers and a routed evacuation line to the safest muster point.
- **Geo Map**: the same story on real geography: pulsing epicentre, heat glow per sensor,
  the evacuation route on the map, and the live alert feed. Click alerts for the explainability drawer.
- **Response**: pick an alert to generate the first ten minutes: evacuation plan with headcount,
  isolation checklist with regulations, timed call-out, evidence freeze, preliminary incident report.
- **Agents**: the nine-agent pipeline with the exact live actions each agent took.
- **Compound Risk / Permits / Compliance**: fusion vs baseline metrics, SIMOPS conflicts,
  clause search, coverage audit, CAPA queue.
- **Data Studio**: upload your own time-series CSV (ts,sensor_id,value) and simulate it,
  or load the bundled Tennessee-Eastman-style continuous-process demo.
- **Template Builder**: define zones + sensors in a form, tick hazard scenarios, press Build.
  Your plant appears in the menu about 15 seconds later with recomputed metrics.

## Bring your own plant, three ways
1. Template Builder tab (no code).
2. JSON file: copy `templates/lpg-bottling.json`, edit, `python run_demo.py --template yourkey`.
3. Real data: `python -m sentinelx.ingest --make-sample` shows the CSV format;
   point the same command at your SCADA or historian export.
   `python -m sentinelx.ingest --make-tep` builds the TEP-style demo from the CLI.

## Deep links
`/?plant=fuels#twin`, `&theme=light`, tabs: #twin #cc #er #agents #risk #permit #reg #studio #builder #guide

## Troubleshooting
- Plant "not built": run `python run_demo.py` (or `--template key`).
- Port busy: another server is on 8000; close it or use `--port 8001`.
- Regenerate everything: delete `output/` and rerun `python run_demo.py` (deterministic, same numbers).
