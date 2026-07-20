# Sentinel-X Architecture

Everything about how the application is put together. Companions: README.md
(overview), DEMO.md (stage script), USERGUIDE.md (user manual), DEVELOPERS.md
(code-level internals), BENCHMARK.md (evaluation).

--------------------------------------------------------------------------------
## 1. Design principles

1. **Deterministic safety core.** Detection, scoring, citations, evacuation and
   reports are plain auditable code with fixed seeds. Reruns give identical
   numbers. The optional LLM only polishes wording and can never alter risk.
2. **The plant is data.** One shared engine; every plant (built-in, JSON,
   form-built, CSV-ingested) is just a template. Nothing is hardcoded per plant.
3. **Ground truth over assertion.** Every judged metric (FNR, lead time, FP) is
   recomputed from labelled scenario timestamps, never quoted.
4. **Offline-first.** SQLite, CPU-only models, CDN-free operation possible;
   the demo cannot be broken by venue wifi.
5. **Burden-of-proof asymmetry.** Silencing an alert requires cited evidence;
   raising one does not. False positives are controlled without false negatives.

--------------------------------------------------------------------------------
## 2. System diagram

```mermaid
flowchart LR
  subgraph Sources["Plant sources"]
    T1[Built-in templates<br/>profiles.py]
    T2[User JSON<br/>templates/*.json]
    T3[Template Builder<br/>POST /api/templates/build]
    T4[CSV ingest<br/>sentinelx.ingest / Data Studio]
    T5[Live push<br/>POST /api/live/push]
  end
  subgraph Pipeline["Agent pipeline (per plant, deterministic)"]
    G[Scenario Engine<br/>24h digital twin] --> A[Anomaly Signal Service<br/>EWMA z + IsolationForest]
    A --> B[Baseline engine<br/>single-sensor rival]
    A --> F[Risk Fusion Engine<br/>patterns.yaml + CRS]
    F --> R[Regulatory RAG<br/>verbatim citations]
    F --> V[Adversarial Verifier<br/>evidence-only downgrades]
    F --> M[Metrics harness<br/>FNR / lead time]
  end
  subgraph Agents["On-demand agents"]
    P[Permit Intelligence<br/>SIMOPS]
    C[Compliance Auditor<br/>coverage + CAPA]
    O[Emergency Orchestrator<br/>evac + report]
  end
  DB[(SQLite<br/>output/&lt;plant&gt;.db)]
  API[FastAPI<br/>api/main.py]
  UI[Dashboard<br/>dashboard/index.html<br/>11 tabs, single file]
  Sources --> G
  Pipeline --> DB
  DB --> API --> UI
  API --> Agents
  T5 --> API
```

--------------------------------------------------------------------------------
## 3. Backend components (sentinelx/)

| Module | Responsibility |
|---|---|
| profiles.py | Template registry: 3 built-ins + loads templates/*.json; schema validation |
| scenario_engine.py | Template-driven 24h twin generator: zones GeoJSON, sensors, workers, musters, permits, work orders, changeovers, LABELLED scenarios |
| anomaly.py | Per-minute sensor scoring (ratio-to-alarm, EWMA z, IsolationForest, trending flag) + the single-sensor baseline engine |
| fusion.py | The core: matches named compound patterns over the zone adjacency graph (shapely buffer), computes CRS, emits alerts with counterfactual panels |
| patterns.yaml | The pattern library (P-01..P-05) + scoring config, SHARED by every plant |
| rag.py | TF-IDF retrieval over clause-chunked OISD/DGMS/Factories Act corpus; citations copied verbatim |
| verifier.py | Downgrades alerts ONLY with cited evidence (open calibration orders on every contributing sensor, no operational corroboration) |
| compliance.py | ComplianceAuditor (pattern-to-statute coverage + CAPA) and PermitIntelligence (SIMOPS conflicts) |
| orchestrator.py | Emergency response: affected+downwind zones, headcount, safe muster, isolation checklist, timed call-out, evidence freeze, preliminary incident report |
| metrics.py | Recomputes FNR/lead time from ground truth; benchmark.py adds false-positive counting across plants |
| ingest.py | CSV -> plant DB (--make-sample, --make-tep); auto-derives zones/meta when absent |
| llm.py | Optional Anthropic narration; template fallback; never decides risk |
| db.py | SQLite layer; one DB per plant (path_for/metrics_path_for) |

### Data model (per-plant SQLite)
`plant_meta, zones(geojson), sensors, readings(ts,sensor_id,value), permits,
work_orders, shift_changeovers, scenarios(ground truth), alerts(contributing,
counterfactual, citation, verifier verdicts as JSON), workers, muster_points`

--------------------------------------------------------------------------------
## 4. API surface (api/main.py)

Plant-scoped endpoints take `?plant=<key>`.

| Endpoint | Purpose |
|---|---|
| GET /api/templates | Registered + ingested plants, built status |
| GET /api/plant | meta + zones GeoJSON + adjacency + sensors |
| POST /api/plant/layout | Align-zones save: recenter zones, rewrite template JSON |
| GET /api/alerts /timeline /metrics /workers /permits /patterns /compliance /scenarios | Module data |
| GET /api/rag/search?q= | Live clause retrieval |
| GET /api/orchestrate/{alert_id} | Full emergency response package |
| POST /api/templates/build | Builder tab: validate + save + run pipeline (~15s) |
| POST /api/ingest/upload | Data Studio: time-series rows -> new plant |
| POST /api/ingest/demo | Build the TEP-style plant |
| POST /api/live/start /stop /push, GET /api/live/poll | Live streaming (below) |

--------------------------------------------------------------------------------
## 5. Frontend (dashboard/index.html, single file, no build step)

- **Design system**: CSS tokens (surface/accent/radius/shadow, light default +
  dark), Inter, sidebar shell + frosted topbar, Tailwind CDN (preflight off).
- **Tabs**: Plant Twin, Live Twin, Geo Map, Response, Agents, Compound Risk,
  Permits, Compliance, Data Studio, Template Builder, User Guide. Deep-linkable
  (#twin, ?plant=, &theme=).
- **Master clock**: `setTime(t)` drives every view from `tl.series` (the full
  day is client-side; `valueAt(sensor,t)` samples it). Replay bar: play,
  1x/2x/4x/10x.
- **Twin layout engine**: zone centroids clustered to a grid, corridors drawn
  between cells, musters projected from lon/lat, Dijkstra evacuation routing
  with hazard penalties; `unprojTwin` inverts the projection so the same route
  draws on the geo map. Gauges use absolute needle endpoints (no transforms).
  Fire/smoke/embers/gas are SMIL animations generated per zone.
- **Geo Map**: MapLibre with a georeferenced basemap image layer (generated
  satellite-style ground, or a user-uploaded Google Maps screenshot), sensor
  heat glow, alarm outlines, pulsing epicentre + banner, evacuation route,
  Align-zones drag mode (saves via /api/plant/layout).
- **Live Twin**: shares the twin stage DOM node; 600 ms polling of
  /api/live/poll; DVR seek bar with hour ticks + anomaly markers (YouTube-live
  style); hourly snapshots; deterministic AI shift log (per anomaly + every 30
  sim-minutes); in-room sensor readouts.

--------------------------------------------------------------------------------
## 6. Live streaming

Server: `_LIVE` in-memory buffer (deque 800, monotonic seq). A daemon thread
replays the selected plant's stored readings one minute-batch per tick
(1/speed s), looping daily; external systems push via POST /api/live/push
(tagged EXT). Client polls with `since=seq`, patches its local series, advances
the live head (`liveMaxT`), and if following, drives `setTime(liveMaxT)` so
every tab tracks the stream. DVR scrubbing is O(1) because the day's data is
already client-side.

--------------------------------------------------------------------------------
## 7. Verified results (python -m sentinelx.benchmark)

22/22 hazardous scenarios detected (0.0% FNR) across 6 plants, 0 false
positives in 144 plant-hours, median lead 50-70 min; baseline on the same
streams: 66.7-100% FNR, 9-10 min lead. Fully reproducible (fixed seeds).

--------------------------------------------------------------------------------
## 8. Deployment and scale-up

- Demo: `python run_demo.py` + uvicorn; share via Cloudflare quick tunnel.
- Production path: OPC-UA/MQTT/historian into `readings` (CSV seam exists),
  e-PTW/CMMS sync into permits/work_orders, TimescaleDB+PostGIS+pgvector via
  docker-compose.yml, notification gateway on the orchestrator fan-out,
  CCTV person-detection into the workers table, LangGraph traces for agents.
- Known limits: single-process in-memory live buffer; uploaded basemaps stored
  per-browser (localStorage); LLM narration optional and non-authoritative.
