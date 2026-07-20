# Sentinel-X Demo Script

A complete, rehearsable walkthrough for the ET AI Hackathon presentation.
Companion docs: README.md (overview), ARCHITECTURE.md (how it works),
USERGUIDE.md (user manual), DEVELOPERS.md (internals).

--------------------------------------------------------------------------------
## 0. Pre-demo checklist (do this before going on stage)

```
cd sentinel-x
.venv\Scripts\activate
python run_demo.py                      # builds every plant, ~2 min, deterministic
python -m sentinelx.ingest --make-tep   # if output/tep.db is missing
uvicorn api.main:app --port 8000
```
- Open http://localhost:8000 and click through every tab once (warms the cache).
- Keep a browser zoom of 90-100 percent; the twin is designed for 1600x900+.
- Optional remote viewers: `cloudflared.exe tunnel --url http://localhost:8000`.
- Everything is offline; venue wifi cannot break the demo.
- If anything looks stale: delete `output/`, rerun `python run_demo.py`.
  Deterministic seeds mean you get IDENTICAL numbers every time.

The headline numbers you will show (verified, recomputed from ground truth):

| Plant                     | Fusion FNR | Baseline FNR | Median lead time |
|---------------------------|-----------|--------------|------------------|
| Integrated Steel (Vizag)  | 0%        | 80%          | 70 min           |
| Fuels Terminal (Paradip)  | 0%        | 80%          | 55 min           |
| Chemical Plant (Dahej)    | 0%        | 80%          | 70 min           |
| LPG Bottling (JSON file)  | 0%        | 66.7%        | 50 min           |
| Compressor (CSV ingest)   | 0%        | 100%         | 70 min           |
| TEP-style (Data Studio)   | 0%        | 100%         | 70 min           |

--------------------------------------------------------------------------------
## 1. The 30-second opening (say this over the Plant Twin tab)

"In January 2025, eight workers died at Visakhapatnam Steel Plant. The gas
sensors were working. The permit system was working. SCADA was working. What was
missing was the layer that connects them: the CO reading was below alarm, the
hot-work permit next door looked routine, the bypassed detector was just a
maintenance entry. Individually harmless, together fatal. Sentinel-X is that
missing layer: it fuses sensors, permits, maintenance and shift data into one
compound-risk picture and acts up to 80 minutes before the incident, with the
exact OISD or Factories Act clause on every alert."

--------------------------------------------------------------------------------
## 2. Main demo (about 8 minutes)

### Beat 1: the incident, live (Plant Twin tab, ~90s)
The app opens mid-incident on the steel plant.
- Point out: departments with per-sensor readouts inside each room, gauge knobs
  showing % of alarm, fire + smoke + drifting gas in the burning zones, workers
  turning red inside the danger footprint, the green evacuation route avoiding
  the hazard and ending at the safe muster point.
- Say: "No single sensor has crossed its alarm. A conventional SCADA panel is
  silent right now."
- Drag the replay slider back to ~08:00, press Play at 4x, let the incident
  build. Point at the status badge flipping from MONITORING to INCIDENT.

### Beat 2: why it fired (Geo Map tab, ~90s)
- Every alert card already shows the verification workflow inline:
  Pattern ✓ → Verify ✓ → Conf 78% → Respond. Point at it: "nothing jumps
  from a pattern straight to an evacuation - the Verifier sits in between."
- Click the newest CRITICAL alert card to open the Explain-This-Alert drawer:
  - "Why was this alert generated?" - the evidence checklist, colour-coded by
    source (sensor / permit / maintenance / people), with live trend deltas.
  - The three-number header: Compound Risk, Confidence, Evidence strength.
    Say: "confidence is computed from corroborating sources, never asserted."
  - The reasoning chain: Sensor Stream → Trend Analysis → Pattern Match →
    Verifier → CRS → Response.
  - Factor contribution bars, then the counterfactuals: "if the detector
    bypass were not open, CRS drops below the alert line - no alert."
  - CCTV as evidence, the Known Uncertainty box ("second detector not yet
    confirming"), the evidence timeline, and the verbatim OISD citation.
- Then flip to Compound Risk tab, scroll to "Suppressed & Downgraded
  Incidents": "and here is the system saying NO - two would-be alerts the
  Verifier silenced with cited calibration orders, at zero missed hazards."
- Say: "Every alert carries its own audit trail. The citation is copied verbatim
  from the corpus, never generated. The score is arithmetic, not vibes."
- (Backup deep link if clicking is awkward on stage: /?alert=9 opens the
  drawer directly.)

### Beat 3: the Visakhapatnam replay, streaming (Live Twin tab, ~2 min)
- Input section: point at the red source line: "this stream includes the
  Visakhapatnam accident replay: CO rising in the coke oven battery while hot
  work was permitted next door and the backup detector was bypassed."
- Pick 30 ticks/s, press Start stream. Show:
  - the raw telemetry scrolling in the live input feed,
  - in-room sensor values climbing,
  - the AI shift log posting summaries every 30 sim-minutes and instantly on
    each anomaly, with the recommended action,
  - anomaly dots landing on the DVR bar.
- Grab the DVR bar and scrub BACK before the incident, like YouTube live:
  "any investigator can rewind the plant." Press LIVE to snap back.

### Beat 4: it is a platform, not a demo (~2 min)
- Sidebar dropdown: switch Steel -> LPG Bottling. Same engine, new plant, new
  metrics chips, twin redraws itself from data. Say: "the LPG plant is ONE JSON
  file; nothing else changed."
- Template Builder tab: show the form. "A safety officer defines their own
  plant here; 15 seconds later every agent runs on it."
- Data Studio tab: "real time-series go here; this TEP-style plant is the
  Tennessee Eastman benchmark shape, ingested from plain CSVs. Baseline missed
  100 percent of its scenarios; fusion caught them all."
- Geo Map legend: "Upload plant map" + "Align zones": upload a Google Maps
  screenshot of the real plant and drag each zone onto its real building;
  saving rewires adjacency, the twin and evacuation routing to real geography.

### Beat 5: the close (Compound Risk + Agents tab, ~60s)
- Compound Risk tab: the FNR bars. "Zero percent false negatives across six
  plants, versus 67 to 100 percent for the single-sensor baseline, on the same
  streams. Median warning: 50 to 70 minutes. That is the metric that saves lives."
- Agents tab: "nine agents, each showing exactly what it did; nothing is a
  black box." Point at the Verifier: 2 downgrades WITH cited evidence: false
  positives controlled without ever buying them with false negatives.

--------------------------------------------------------------------------------
## 3. Extended material (if time allows or asked)

- Response tab: full orchestration of the first ten minutes (headcount,
  isolation checklist with regulations, timed call-out, evidence freeze,
  preliminary incident report naming the Chief Inspector of Factories).
- Permits tab: the SIMOPS conflict (hot work x line breaking, OISD-STD-105 cl 7.1)
  caught from permit data alone, before any sensor moved.
- Compliance tab: live clause search; 100 percent pattern-to-statute coverage;
  auto-raised CAPA items.

--------------------------------------------------------------------------------
## 4. Likely judge questions, with answers

Q: Is the AI deciding safety actions?
A: No. Detection, scoring, citations and response plans are deterministic,
   auditable code. The optional LLM only rewrites finished alerts into operator
   language and cannot alter risk, scores or citations.

Q: Your data is synthetic. Why should we trust the numbers?
A: The generator injects labelled scenarios with known onset and critical
   times, so FNR and lead time are computed against ground truth, not asserted.
   The same pipeline ingests real CSVs unchanged (shown live in Data Studio),
   and the patterns encode physics plus procedure, not tuned thresholds.

Q: How does this deploy in a real plant?
A: Readings via OPC-UA/MQTT/historian into the same tables (CSV path shown);
   permits and work orders sync from e-PTW/CMMS; the live push endpoint accepts
   any external stream today. SQLite swaps for TimescaleDB/PostGIS at scale
   (compose file included).

Q: What about false alarms / alert fatigue?
A: The adversarial Verifier can silence an alert only WITH cited evidence
   (e.g. every contributing sensor under an open calibration order). Silencing
   requires proof; alerting does not. Demonstrated by the benign scenario in
   every plant.

Q: What about CCTV?
A: The worker-location layer is roster-based today; person-detection on
   existing cameras drops into the same table (roadmap item, architecture ready).

--------------------------------------------------------------------------------
## 5. Recovery moves (if something goes wrong on stage)

- Page blank after a restart: hard-refresh (Ctrl+F5); check the server window.
- Wrong plant showing: the plant is in the URL: /?plant=steel#twin.
- Stream not visible: Live Twin -> Start stream (it does not auto-start).
- Any data weirdness: `python run_demo.py` rebuilds everything identically in
  about two minutes; the numbers cannot drift because seeds are fixed.
