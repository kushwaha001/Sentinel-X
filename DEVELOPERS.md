# Sentinel-X Developer Internals

Companion to USERGUIDE.md (user-facing) and README.md (project overview). This file
documents how the moving parts work so a new developer can extend them.

## 1. Data model and flow
```
templates (profiles.py / templates/*.json / ingest CSVs)
  -> scenario_engine.generate(con, template)   one SQLite DB per plant: output/<key>.db
  -> anomaly.compute_signals                   ratio, EWMA z, IsolationForest, trending flag
  -> anomaly.run_baseline                      single-sensor rival engine (judged against)
  -> fusion.FusionEngine.run                   pattern match over zone adjacency graph -> alerts
       + rag.RegulatoryRAG.cite                verbatim clause citations (TF-IDF)
       + verifier.Verifier.review              evidence-cited downgrades only
  -> metrics.evaluate                          FNR / lead time from labelled ground truth
  -> compliance / orchestrator                 SIMOPS, CAPA, emergency response packages
```
Every judged number is recomputed from the scenarios table (ground truth), never asserted.

## 2. Plant templates (the generality layer)
- `profiles.py` holds built-in template dicts and loads `templates/*.json` at import.
  Required keys: key, name, site, sector, center, zw, zh, zones, sensors, workers, musters, specs.
- Zones must sit ~0.004 deg apart: shapely adjacency uses a 0.0009 buffer, so a wider
  gap silently breaks adjacent-scope patterns (this bit us once in the fuels template).
- `POST /api/templates/build` (Template Builder tab) validates, writes the JSON,
  runs the full pipeline synchronously (~15 s), and registers the template in-process.
- `sentinelx/ingest.py` converts CSVs into a plant DB (`--make-sample`, `--make-tep`).

## 3. The dashboard (dashboard/index.html, single file)
- No build step. CDN: MapLibre, Tailwind (preflight disabled), Inter/JetBrains Mono.
- Design tokens in `:root` (+ `[data-theme="light"]` overrides): --surface, --accent,
  --accent-soft, --radius, --radius-sm, --shadow. Light is the default theme.
- All data loads in `boot()` via `api(path)` which appends `?plant=` from the URL.
- Master clock: `setTime(t)` drives EVERYTHING (twin, geo map, alert feed, live views).
  `tl.series` holds the bucketed day of readings; `valueAt(sensorId, t)` samples it.

### Twin layout (nothing hardcoded)
`computeLayout()` clusters zone centroids into a grid (clusterAxis with half-footprint
tolerance), assigns rooms to cells, draws corridor grid lines, projects muster points
from lon/lat, and stores geo bounds. `buildGraph()` builds the corridor node graph
(rooms connect via door nodes wired into their corridor line). `dijkstra()` routes with
a +3000 penalty within 120 px of hazard-zone centres; `chooseMuster()` prefers musters
outside the affected set, then non-hazardous zones (mirrors orchestrator.py).
`unprojTwin(px, py)` inverts the projection so the same route draws on the geo map.

### Gauges
Needles are positioned by absolute x2/y2 endpoints (`apt()` polar helper).
NEVER use CSS transforms or the SVG transform attribute on them: transform-box +
attribute rotate() conflict and send needles flying across the screen.

### Animations
Fire/smoke/embers and gas drift are SMIL (`animateTransform`/`animateMotion`) inside
per-zone groups generated in `buildTwin()`; visibility is toggled by classes
(`.fire-grp.on`, `.gas-cloud.on`) from `updateTwin()`. In-room sensor read-outs are
`<text id="tw-sv-<sensorId>">` nodes updated each tick.

## 4. Live streaming (Live Twin tab)
Server (`api/main.py`):
- `_LIVE` in-memory state: deque(800) buffer, monotonically increasing `seq`.
- `POST /api/live/start {plant, speed}`: daemon thread replays the plant's stored
  readings one minute-batch per tick (tick period = 1/speed s), looping at day end.
- `POST /api/live/push {sensor_id, value, ts?}`: external integration point; events
  are tagged `src: "ext"`.
- `GET /api/live/poll?since=<seq>`: returns events after seq (max 300) + status.

Client (600 ms poll loop, `livePoll()`):
- Patches `liveLatest` / `liveMM` (min/max), renders the scrolling feed and the
  per-sensor detail cards.
- `liveMaxT` = furthest streamed sim-time = the "live head".
- If `liveFollow` and the Live tab is active, calls `setTime(liveMaxT)`, so the twin,
  geo map, alert feed and every other tab follow the stream.

### DVR seek bar (YouTube-style)
`#live-dvr`: an invisible `<input type=range>` over a rail. Red fill = buffered
portion `[T0, liveMaxT]`. Scrubbing sets `liveFollow = false` and seeks with
`setTime()`; the `● LIVE` button re-attaches to the head. Markers overlay:
hour ticks + one dot per compound alert (red CRITICAL / amber HIGH) whose ts is
inside the buffered window. Everything works because the full day is already client-side;
seeking is O(1) resampling, no server round trip.

### Snapshots and AI summaries
In `livePoll()` after each batch:
- New compound alert entering the buffer -> anomaly snapshot row + instant AI summary
  (`seenLiveAlerts` dedupes).
- Hourly default snapshot when the hour boundary passes with nothing anomalous.
- Periodic AI summary every 30 sim-minutes (`lastSumT`).
AI summaries are deterministic templates built from `computeIncident(t)` + top-3
sensor loads: consistent with the design rule that the LLM never decides risk.
To use a real LLM here, swap `aiSummarize()` for a call to a narration endpoint that
wraps `llm.Narrator` - keep the same inputs.

### Live feed data source
The simulated stream replays the SELECTED plant's stored telemetry. For the steel
plant that includes scenario S1, the Visakhapatnam accident replay (CO ramp in the
coke oven battery 09:00-13:00 + hot-work permit next door + bypassed detector), so
the live feed literally re-runs the accident case minute by minute.

## 4b. Explainability layer (AI transparency)
Every fusion alert has a full causal explanation at `GET /api/explain/{alert_id}?plant=`,
computed by `sentinelx/explain.py` (class `Explainer`) from the same rows the fusion
engine scored - deterministic, never free-form:
- `checklist` - "why was this alert generated" lines with 15-min trend deltas from `readings`
- `factors` - each contributing condition's CRS weight and normalised share (contribution bars)
- `confidence_pct` / `evidence_strength` / `status` - evidence-based confidence: +0.09 per
  extra factor, bonuses for a >=80% sensor, multi-sensor confirmation, Verifier ENDORSED and
  CCTV corroboration; capped at 0.40 when DOWNGRADED. The dashboard mirrors this exact
  formula in JS as `confOf(a)` - keep the two in sync.
- `counterfactuals` - CRS recomputed with each factor removed (fusion formula, ratio-scaled
  to the stored score), e.g. "without the bypass: CRS 0.52 - no alert"
- `timeline` - when each piece of evidence entered the picture (permit issue, WO open,
  sensor trend start, verdict)
- `cctv` - corroborates (intrusion near the alert) or fails-to-contradict
- `uncertainty` - silent same-kind detectors, open calibration orders, single-instrument evidence
- `chain` - Sensor Stream -> Trend Analysis -> Pattern Match -> Verifier -> CRS -> Response

`GET /api/health?plant=` powers the topbar "Feeds N/N healthy" chip (sensor channels
reporting + one camera per zone + patterns/clauses counts).

The drawer renders all of it (`renderExplain()` in index.html, cached per alert). Deep link
straight into an explanation with `/?alert=<id>` - handy for demos. Downgraded alerts are
additionally surfaced in the Compound Risk tab's "Suppressed & Downgraded Incidents" section.

Built on top of the same layer:
- What-If Simulator (drawer): untick a contributing condition and `whatIfApply()` recomputes
  the CRS client-side with `_wiCrs()` (mirror of the engine formula, ratio-scaled to the
  stored score) - the interactive counterfactual.
- Predictive Watch: `forecastETA(sensor, t)` projects the trailing 30-min trend linearly to
  the alarm limit (shown on the twin sidebar and live sensor cards; capped at 6 h out).
- Plant Risk Index chart (Compound Risk tab): max active CRS sampled every 10 min across the
  shift, alerts as clickable dots, thresholds as dashed lines.
- Ask Sentinel tab: UI over `GET /api/chat?q=` (text-to-SQL; Claude if ANTHROPIC_API_KEY is
  set, deterministic query templates offline; server refuses anything that is not a SELECT).
- Incident report download: `downloadReport()` serialises the orchestrator package to
  markdown client-side.

## 5. Adding things
- New pattern: append to `patterns.yaml` (condition types listed at the top of that
  file); every plant gets it automatically.
- New agent: module in `sentinelx/`, endpoint in `api/main.py`, card in `agentDefs()`.
- New tab: nav item (`data-tab`), `<div class="view" id="view-<name>">`, TITLES entry,
  render function called from `boot()`.
- Real streaming ingress: bridge OPC-UA/MQTT into `POST /api/live/push`; for
  persistence also INSERT into `readings` and rerun the pipeline periodically.

## 6. Gotchas
- Windows PowerShell quoting mangles inline `python -c` heredocs: write temp scripts.
- `/api/templates` lists registry templates AND any `output/*.db` with plant_meta.
- The metrics files are `<plant>.metrics.json` (default plant: `metrics.json`).
- The twin stage `#twin-stage` is ONE DOM node shared by the Plant Twin and Live Twin
  tabs; `activateTab()` moves it. Do not duplicate the SVG ids.
- Deterministic seeds everywhere (42, 7, 11): rerunning regenerates identical numbers.
