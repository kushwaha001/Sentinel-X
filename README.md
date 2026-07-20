# Sentinel-X - Compound Risk Intelligence for Zero-Harm Operations

AI-powered industrial safety **platform** (not a single-plant demo) that fuses
sensor streams, permits-to-work, maintenance orders and shift data into a live
compound-risk picture - detecting dangerous combinations that no single sensor
would flag, hours before they become critical, with the exact OISD / DGMS /
Factories Act clause cited on every alert.

The plant itself is just **data**: pick a built-in template (steel plant, fuels
terminal, chemical plant, LPG bottling), drop a JSON file in `templates/` to add
your own, or bulk-ingest real sensor CSVs - the same multi-agent pipeline runs
unchanged on all of them, and every judged metric is recomputed per plant.

Runs fully offline on any laptop. No GPU needed. No database server needed (SQLite).

--------------------------------------------------------------------------------
## 1. Quick start (5 minutes)

Requires Python 3.10+ (3.11/3.12 recommended).

```bash
# 1. unzip and enter the project
cd sentinel-x

# 2. create a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 3. install dependencies (all CPU-only, ~1 min)
pip install -r requirements.txt

# 4. build EVERY plant template: generate -> detect -> fuse -> metrics, per plant
python run_demo.py
#    (python run_demo.py --list shows templates; --template fuels builds one)

# 5. launch the dashboard
uvicorn api.main:app --port 8000
# open http://localhost:8000 - switch plants from the header dropdown
```

`run_demo.py` ends with the cross-plant table you will put on your results slide:

```
ALL TEMPLATES BUILT
  steel      fusion FNR 0.0%  vs  baseline FNR 80.0%   median lead 70.0 min
  fuels      fusion FNR 0.0%  vs  baseline FNR 80.0%   median lead 55.0 min
  chemical   fusion FNR 0.0%  vs  baseline FNR 80.0%   median lead 70.0 min
  lpg        fusion FNR 0.0%  vs  baseline FNR 66.7%   median lead 50.0 min
```

One engine, four different plants, zero code changes - that line IS the
scalability story.

The dashboard is a seven-tab operations console with a **plant picker** and a
**light / dark theme toggle** in the header (see section 3a):

  - **Plant Twin**  - the hero view. An animated SVG floor-plan digital twin
    **derived entirely from the selected plant's data** (zone centroids are
    clustered into a grid, corridors drawn between cells, musters projected from
    real lon/lat): departments as rooms, a circular sensor-load gauge (knob) per
    zone with a live needle, gas-diffusion clouds, fire flicker at burning zones,
    worker "crowd" dots that turn red inside the danger footprint, pulsing alert
    rings, and an animated green **safe-evacuation route** - a corridor-graph
    shortest path with hazard-avoidance weighting from the epicentre to the
    correct clear muster point. Everything animates over the replay clock.
  - **Agents**  - the multi-agent workflow made visible: all nine agents as a
    pipeline, each with its live per-plant stats and a detail sidebar listing the
    exact actions it took (which patterns matched, which alerts the Verifier
    downgraded and on what evidence, which SIMOPS conflicts were flagged...).
  - **Map**  - geospatial view (MapLibre) with live zone risk coloring, sensor
    dots sized by % of alarm, workers, musters, the 24h replay slider and the
    live alert feed. Click any alert for the explainability drawer (Swiss-cheese
    barrier view, CRS math, counterfactual, Verifier trail, citation).
  - **Compound Risk**  - fusion-vs-baseline benchmark (FNR, lead time), the
    per-scenario detection table, and the compound-risk pattern library.
  - **Permits**  - active permit gantt + detected SIMOPS conflicts.
  - **Compliance**  - live RAG search over the corpus, the pattern-to-statute
    coverage audit, and auto-generated corrective actions.
  - **Response**  - pick any compound alert to orchestrate the first ten
    minutes: evacuation plan + live headcount, muster point, energy-isolation
    checklist, multi-channel notification fan-out, frozen evidence snapshot, and
    a regulatory-compliant preliminary incident report.

Tabs are deep-linkable (`#twin`, `#agents`, `#cc`, `#risk`, `#permit`, `#reg`,
`#er`); `/?plant=fuels#twin` opens a specific plant, `&theme=light` forces a theme.

--------------------------------------------------------------------------------
## 1a. Proving it generalises - the 3-minute judge demo

The strongest answer to "will this work outside your demo plant?" is to show it,
live, three ways (all offline):

1. **Switch plants live.** In the header dropdown flip Steel -> Fuels Terminal ->
   Chemical -> LPG. The twin redraws a different plant, the alerts, permits,
   compliance audit and response plans all change, and the FNR / lead-time chips
   are *recomputed for that plant* - same engine, no code changes.
2. **Add a plant with one JSON file.** Open `templates/lpg-bottling.json` on
   screen: "this file is the entire plant definition". Point out it was built by
   `python run_demo.py` like any built-in - and the pattern library that catches
   its hazards is the same shared `patterns.yaml`.
3. **Bring real data.** `python -m sentinelx.ingest --make-sample` writes plain
   CSVs (readings/sensors/zones/permits/work-orders/ground-truth); one ingest
   command later a fifth plant ("Compressor - Hazira") appears in the picker with
   its own recomputed metrics. Swap those CSVs for a SCADA/historian export or
   the Tennessee Eastman dataset and nothing downstream changes.

Close with the cross-plant table from `run_demo.py` (section 1): detection
quality holds across every plant because patterns encode *physics + procedure*
(gas + hot work + dead detector), not plant-specific thresholds.

--------------------------------------------------------------------------------
## 1b. What the user actually does (operator workflow)

Sentinel-X's user is the **safety officer / control-room shift team**:

1. Live monitoring - the Plant Twin runs on the wall: gauges per department,
   workers on shift, all zones nominal.
2. A compound alert fires (e.g. CO trending at 61% of alarm + hot-work permit
   next door + detector bypassed). The zone pulses red, the twin shows fire/gas,
   at-risk workers highlight, and a safe evacuation route to the correct muster
   point draws itself. No single-sensor alarm has fired yet - this is the
   20-80 minute head start.
3. Investigate - one click opens the explainability drawer: which barriers
   failed (Swiss cheese), the CRS math, the counterfactual ("legacy SCADA is
   still silent"), the Verifier's verdict, and the exact statutory clause.
4. Act - "Full response plan" gives the orchestrated first ten minutes:
   who to evacuate where, isolation checklist, timed call-out, evidence freeze,
   and a preliminary incident report ready for the Chief Inspector of Factories.
5. Prevent - between incidents, Permits flags SIMOPS co-issuance before jobs
   start, and Compliance keeps a CAPA queue backed by clause citations.

--------------------------------------------------------------------------------
## 2. Optional: enable LLM narration

The safety logic is deterministic by design (reproducible, auditable). An LLM
only rewrites alert objects into operator-friendly language:

```bash
pip install anthropic
export ANTHROPIC_API_KEY=sk-ant-...      # Windows: set ANTHROPIC_API_KEY=...
python run_demo.py
```

No key / no internet => template narration is used automatically. The demo is
identical in structure, which is your offline fallback if venue wifi dies.

--------------------------------------------------------------------------------
## 3. Project layout

```
sentinel-x/
  run_demo.py               one-command multi-template pipeline (--list / --template)
  requirements.txt
  docker-compose.yml        optional Postgres upgrade path (see section 5)
  templates/                ADD YOUR OWN PLANT HERE - one JSON file per plant
    lpg-bottling.json       working example custom plant (see templates/README.md)
  sentinelx/
    profiles.py             plant template registry (steel / fuels / chemical) +
                            loader for templates/*.json - the generality layer
    scenario_engine.py      template-driven digital-twin generator: zones GeoJSON,
                            sensors, workers, musters, permits, work orders,
                            shifts, LABELLED ground-truth scenarios
    ingest.py               Bring-Your-Own-Data CSV loader (+ --make-sample);
                            turns real sensor history into a first-class plant
    patterns.yaml           the innovation core: named compound-risk patterns +
                            CRS scoring config, SHARED by every plant
    anomaly.py              per-sensor signals (EWMA z + IsolationForest) + the
                            single-sensor BASELINE engine you are judged against
    fusion.py               Risk Fusion engine: pattern matching over the zone
                            adjacency graph, CRS, counterfactual generation
    rag.py                  Regulatory RAG (TF-IDF over clause chunks)
    verifier.py             adversarial Verifier (evidence-cited downgrades only)
    compliance.py           Compliance Audit agent (pattern->statute coverage +
                            corrective actions) AND Permit Intelligence (SIMOPS)
    orchestrator.py         Emergency Response Orchestrator (evac + notify +
                            evidence + preliminary incident report)
    llm.py                  optional Anthropic narration (safe fallback)
    metrics.py              regenerates every judged number from ground truth
    db.py                   SQLite layer (one DB per plant in output/)
  rag_corpus/               clause-chunked regulatory summaries (add real PDFs' text here)
  api/main.py               FastAPI backend; every endpoint takes ?plant=<key>
  dashboard/index.html      7-tab console: data-driven SVG plant twin, agent
                            workflow, MapLibre map, light/dark theme, plant picker
                            (single file; CDN libs: MapLibre, Tailwind, fonts)
  output/                   <plant>.db + <plant>.metrics.json (generated)
```

### 3a. Modules -> problem-statement mapping

The problem statement lists six illustrative modules; each is implemented:

| Problem-statement module            | Where it lives                              | Dashboard tab          |
|-------------------------------------|---------------------------------------------|------------------------|
| Compound Risk Detection Engine      | `fusion.py` + `patterns.yaml`               | Compound Risk          |
| Geospatial Safety Heatmap           | zones GeoJSON + adjacency + worker layer    | Command Center / Plant Twin |
| Incident Pattern / Regulatory RAG   | `rag.py` + `rag_corpus/`                     | Regulatory & Compliance|
| Digital Permit Intelligence Agent   | `compliance.py` (`PermitIntelligence`)      | Permit Intelligence    |
| Emergency Response Orchestrator     | `orchestrator.py`                           | Emergency Response     |
| Quality & Compliance Audit Agent    | `compliance.py` (`ComplianceAuditor`)       | Regulatory & Compliance|

### 3b. API endpoints (all read-only, served by `api/main.py`)

Every plant-scoped endpoint accepts `?plant=<key>` (omit = steel).

```
GET /                      the dashboard
GET /api/templates         registered + ingested plants, built status
GET /api/plant             plant meta + zones GeoJSON + adjacency + sensors
GET /api/alerts            all alerts (fusion + baseline)
GET /api/timeline          per-sensor value series (bucketed)
GET /api/metrics           judged metrics (fusion vs baseline)
GET /api/workers           worker-location layer + muster points + headcount
GET /api/permits           active permits + SIMOPS conflict findings
GET /api/patterns          compound-risk pattern library + scoring config
GET /api/rag/search?q=..   live retrieval over the regulatory corpus
GET /api/compliance        pattern->statute coverage audit + corrective actions
GET /api/orchestrate/{id}  full emergency response package for a fusion alert
```

--------------------------------------------------------------------------------
## 4. How the pieces map to the judging criteria

| Judged metric | Where it lives | Demo moment |
|---|---|---|
| Compound accuracy vs single-sensor baseline | anomaly.run_baseline vs fusion.FusionEngine on the SAME stream | metrics table; toggle "show baseline engine" in the dashboard |
| Prediction lead time | metrics.py computes T-minus per scenario from known critical timestamps | "DETECTED T-80m" on the S1 Visakhapatnam replay |
| Geospatial evidence | zones GeoJSON + adjacency graph + map coloring | click through an alert while the zone burns red |
| Regulatory coverage | rag_corpus/ + structured citations on every alert | OISD-STD-105 cl. 6.2.1 on the P-01 card |
| False negative reduction | FNR 0% vs 80% in metrics.json | the headline slide |
| FP control without FN cost | verifier.py burden-of-proof design | S6: downgraded WITH cited calibration evidence |

--------------------------------------------------------------------------------
## 5. Integration roadmap (how a real plant plugs in)

The CSV loader is the integration seam - anything that can produce those CSVs
(or call the same inserts) becomes a live plant. Priority order for production:

1. **SCADA / IoT connectors**: OPC-UA and MQTT subscribers writing into
   `readings` continuously (the anomaly service and fusion sweep already operate
   on whatever appears there); historian back-fill via the existing CSV path.
   Real datasets to validate on today: Tennessee Eastman (Kaggle
   `afrniomelo/tep-csv`, labelled fault times => real lead-time numbers), UCI
   Gas Sensor Array for gas channels.
2. **Permit-to-work & CMMS sync**: nightly (or webhook) pull from the e-PTW and
   maintenance systems into `permits` / `work_orders` - this is the data most
   plants already have but never correlate.
3. **Real regulatory corpus**: drop clause-chunked text of OISD-STD-105/116,
   DGMS circulars and the Factories Act into `rag_corpus/*.txt` (header format
   shown in the existing file); upgrade retrieval to embeddings + pgvector.
4. **Notification gateway**: wire the orchestrator's timed fan-out to real
   channels (PA system relay, SMS/WhatsApp Business, auto-dialer, e-mail) - the
   message payloads are already generated per channel.
5. **CCTV / CV layer**: person-detection on existing cameras feeding the
   worker-location table (replacing the shift-roster approximation) - zone
   occupancy is already first-class in the risk + evacuation logic.
6. **Postgres scale-out**: `docker compose up -d` starts TimescaleDB(+PostGIS+
   pgvector) + Redis; port db.py to psycopg (hypertable `readings`, PostGIS
   `zones`), keep SQLite as the offline demo mode.
7. **Knowledge graph / LangGraph**: promote the context graph to a typed
   equipment-permit-risk graph; wrap the agents as LangGraph nodes with
   checkpointed traces feeding the Agents tab.

--------------------------------------------------------------------------------
## 6. Troubleshooting

- `ModuleNotFoundError`: activate the venv, rerun `pip install -r requirements.txt`.
- Blank map: the map background is intentionally dark (offline style, no tiles
  needed); zones and sensors draw on top after `/api/plant` loads - check the
  browser console and that `python run_demo.py` ran first.
- Port busy: `uvicorn api.main:app --port 8001`.
- Regenerate everything from scratch: delete `output/` and rerun `run_demo.py`
  (deterministic seed => identical numbers every time).
