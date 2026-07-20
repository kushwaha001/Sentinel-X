# Builds Sentinel-X_Demo_Video_Script.docx for the ET AI Hackathon 2026 demo video.
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

ACCENT = RGBColor(0x0F, 0x76, 0x6E)
DIM = RGBColor(0x47, 0x55, 0x69)

doc = Document()
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(10.5)

def h1(t):
    p = doc.add_heading(t, level=1)
    for r in p.runs: r.font.color.rgb = ACCENT
    return p

def h2(t):
    p = doc.add_heading(t, level=2)
    for r in p.runs: r.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
    return p

def para(t, bold=False, italic=False, color=None, size=None):
    p = doc.add_paragraph()
    r = p.add_run(t)
    r.bold = bold; r.italic = italic
    if color: r.font.color.rgb = color
    if size: r.font.size = Pt(size)
    return p

def bullets(items, style="List Bullet"):
    for it in items:
        doc.add_paragraph(it, style=style)

def scene(num, title, time, do_items, say):
    h2(f"Scene {num}: {title}   [{time}]")
    para("ON SCREEN / DO:", bold=True, color=DIM, size=9.5)
    bullets(do_items)
    para("VOICEOVER (say):", bold=True, color=DIM, size=9.5)
    p = doc.add_paragraph()
    r = p.add_run(say)
    r.italic = True

# ---------------- Title ----------------
t = doc.add_heading("SENTINEL-X", level=0)
for r in t.runs: r.font.color.rgb = ACCENT
para("Demo Video Script and Judging-Criteria Walkthrough", bold=True, size=14)
para("ET AI Hackathon 2026 - Problem Statement 1: AI-Powered Industrial Safety "
     "Intelligence for Zero-Harm Operations", color=DIM)
para("Target video length: 9 to 10 minutes (each scene lists its own timing; trim the "
     "optional scenes if the rules ask for 5 minutes).", italic=True, color=DIM)

# ---------------- One-line pitch ----------------
h1("The one-line pitch (memorise this)")
para('"Eight workers died at Visakhapatnam with working gas detectors, valid permits and a '
     'running SCADA system - because nothing connected the data in time. Sentinel-X is the '
     'layer that was missing that morning: it fuses sensors, permits, maintenance, shifts '
     'and CCTV into one compound risk picture, explains every alert like a colleague would, '
     'and on the same data cuts the missed-hazard rate from 80% to zero."', bold=True)
para("Delivery notes: speak slowly in Scenes 1 and 10; those are the two moments the judges "
     "will remember. Everywhere else, let the product move and keep your voice matter-of-fact: "
     "the contrast between calm engineering and what is at stake IS the emotional effect. "
     "Never say 'as you can see'. Pause for one full second after 'All eight died.'",
     italic=True, color=DIM)

# ---------------- Pre-recording checklist ----------------
h1("Pre-recording checklist (10 minutes before you hit record)")
bullets([
    "Start the server: .venv\\Scripts\\python -m uvicorn api.main:app --port 8000 (from the sentinel-x folder).",
    "Open http://localhost:8000 in a maximised browser window (record localhost, not the tunnel: zero latency).",
    "Pick the light or dark theme now and keep it for the whole video (toggle is bottom-left).",
    "Confirm the plant picker shows Integrated Steel Plant (Visakhapatnam) - that is the accident replay plant.",
    "Confirm the topbar chips read: Feeds 18/18 healthy, Fusion FNR 0%, Baseline FNR 80%, Median Lead 70 min.",
    "Keep these deep links in other tabs as fallbacks: /?alert=9 (opens the explanation drawer directly), "
    "/#risk, /#live, /?plant=fuels#twin.",
    "Optional: pre-build the TEP demo plant (Data Studio tab, one click) so Scene 9 has no wait.",
    "Record at 1080p or higher, system audio off, microphone tested. Hide bookmarks bar.",
    "python -m sentinelx.benchmark was already run; output/benchmark_report.md exists if you want to show it.",
])

# ---------------- Scenes ----------------
h1("The script, scene by scene")

scene(1, "The hook - why this exists", "0:00 - 0:45", [
    "Start on the Plant Twin tab, twin animating, all zones nominal.",
    "Do not click anything yet. Let the twin breathe behind your voice.",
], "In January 2025, eight workers at the Visakhapatnam Steel Plant said goodbye to their "
   "families and went to work, like any other morning. That day, entrapped gas exploded in "
   "the coke oven battery. All eight died. (pause) Here is the part that should not let any "
   "of us sleep: the plant had gas detectors. It had a permit system. It had SCADA. The "
   "warning was sitting in the data - and nothing connected it to a decision in time. India "
   "loses over 6,500 workers to industrial accidents every year, and in most of those "
   "plants, the technology already exists. What is missing is the intelligence between the "
   "systems. This is Sentinel-X. We built the layer that should have existed that morning - "
   "and what you are looking at is a live digital twin of that same steel plant.")

scene(2, "The compound incident, live (Innovation)", "0:45 - 2:00", [
    "Press Play on the replay bar. Let the sim clock run toward the incident (or drag the "
    "slider to about 20:50).",
    "When the incident fires: zone rings red, fire and gas animate, the badge flips to "
    "INCIDENT, the label 'predicted hazard footprint' appears under the gas cloud.",
    "Point the cursor at the workers: epicentre dots fade and animated dots stream along the "
    "green route to the muster point; adjacent-zone workers pulse red.",
    "Point at the right sidebar: the incident card shows severity, clickable CRS with "
    "confidence, and the workflow strip Pattern -> Verify -> Conf -> Evacuate.",
    "BEFORE the incident fires, point at the sidebar's Predictive Watch: it forecasts when "
    "each rising sensor will cross its alarm at the current trend ('GS-101 alarm ~13:40').",
], "Notice the Predictive Watch on the right: before anything is wrong, Sentinel-X is "
   "already projecting when each rising sensor will cross its alarm at the current trend. "
   "That is prediction lead time you can see. Now watch what fires this alert. No single sensor is in alarm. A gas trend at 57% of its "
   "limit, a hot work permit next door, and a bypassed backup detector. Three safe-looking "
   "facts that are lethal together: the exact Visakhapatnam pattern. Sentinel-X calls it a "
   "compound risk, scores it, ranks the severity, and immediately routes every worker along "
   "a safe corridor to the muster point, avoiding the predicted hazard footprint. A "
   "threshold-based SCADA system stays silent through every second of this. At Visakhapatnam "
   "it stayed silent to the end. Here, somebody is finally watching the whole picture.")

scene(3, "Explain This Alert - the AI is not a black box (Innovation + UX)", "2:00 - 3:30", [
    "Click the CRS pill in the twin sidebar (or the card in the Geo Map feed). The "
    "explanation drawer opens. Fallback: open /?alert=9.",
    "Scroll slowly through, top to bottom, naming each block:",
    "1. 'Why was this alert generated?' checklist, colour-coded by evidence source.",
    "2. The three numbers: Compound Risk 0.968, Confidence 78%, Evidence Moderate.",
    "3. Reasoning chain: Sensor Stream -> Trend Analysis -> Pattern Match -> Verifier -> CRS -> Response.",
    "4. Factor contribution bars (which source carried how much of the score).",
    "5. Counterfactual: 'if the detector bypass were not open, CRS drops below the alert line'.",
    "6. CCTV as evidence, the Known Uncertainty box, the evidence timeline.",
    "7. THE MONEY MOMENT - the What-If Simulator: untick 'detector bypass WO-399' and watch "
    "the CRS bar collapse below the alert threshold, live, on camera.",
    "8. The verbatim OISD clause citation at the bottom.",
], "A refinery manager's first question is always: why? So every alert carries its own "
   "explanation. The checklist shows each piece of evidence with its live trend. Confidence "
   "is computed from corroborating sources, never asserted. The contribution bars show what "
   "carried the score, and the counterfactual shows what would have kept the plant safe: "
   "close the bypass and this alert never fires. The system even states what it does not "
   "know: the second detector has not confirmed yet. And here is my favourite part: the "
   "What-If Simulator. I untick the detector bypass, and the score collapses below the alert "
   "line. That is not just an explanation, that is the intervention that keeps the plant out "
   "of the incident, computed with the exact same formula the engine used. The regulation "
   "quoted at the bottom is copied verbatim from the OISD corpus, never generated. The score "
   "is arithmetic, not vibes - because no operator should have to trust a black box with "
   "other people's lives.")

scene(4, "Geospatial safety picture (Geospatial evidence)", "3:30 - 4:15", [
    "Switch to the Geo Map tab. The same incident is telling its story on real geography: "
    "pulsing epicentre, alarm outlines, labelled sensor dots breathing with load, the "
    "evacuation route drawn on the map.",
    "Point at the legend: sensor colours, muster points.",
    "Briefly show 'Upload plant map' and 'Align zones' in the legend: upload a Google Maps "
    "screenshot of any real plant, drag departments onto their buildings, and save.",
], "The same intelligence, on real geography. Every sensor is a labelled dot that grows and "
   "changes colour with load, the epicentre pulses, and the evacuation route is drawn on the "
   "map. And this is not our map only: a safety officer uploads a satellite screenshot of "
   "their own plant, drags each department onto its real building, and Sentinel-X rewires "
   "adjacency, the twin, and evacuation routing to the real layout.")

scene(5, "Live streaming and the Visakhapatnam replay (Technical excellence)", "4:15 - 5:30", [
    "Switch to the Live Twin tab. The stream is already running (live by default).",
    "Point at the right sidebar top to bottom: Input section with the red Visakhapatnam "
    "replay note and the curl command for POST /api/live/push; the Sensor stream feed; the "
    "new Operational events feed (permits, PPE and intrusion events, Verifier downgrades); "
    "sensor detail cards; the AI shift log; snapshots.",
    "Grab the DVR bar and scrub back before the incident, then press LIVE to snap back.",
], "The twin is not a replay only, it is a live system. And this stream deserves a moment "
   "of respect: it is the Visakhapatnam accident, re-run minute by minute - the same rising "
   "CO, the same hot-work permit next door, the same bypassed detector - this time with the "
   "missing layer switched on. Telemetry on the left, and on the right, two feeds: raw "
   "sensor data, and operational events: permits issuing, CCTV detections, and the "
   "Verifier's decisions, as they happen. The bar at the bottom works like YouTube "
   "Live: any investigator can rewind the plant to any minute, then jump back to live. Real "
   "plants integrate by POSTing to one endpoint: this is how an OPC-UA or MQTT bridge "
   "plugs in. We have also streamed SKAB, a real labelled industrial dataset, through this "
   "exact pipe.")

scene(6, "The multi-agent system (Technical excellence)", "5:30 - 6:15", [
    "Switch to the Agents tab. Scroll the ten-agent pipeline slowly.",
    "Click the Adversarial Verifier and read one downgrade action aloud.",
    "Click the CCTV Analytics agent: occupancy, PPE, intrusion events.",
], "Under the hood, Sentinel-X is ten specialised agents in a pipeline, and this page shows "
   "the real actions each one took on this plant's data: patterns matched, clauses cited, "
   "conflicts flagged. One deserves a highlight: the Adversarial Verifier. It is only "
   "allowed to silence an alert by citing evidence, like an open calibration order on every "
   "contributing sensor. Silencing requires proof; alerting does not. That is how we cut "
   "false positives without ever buying them with false negatives.")

scene("6b", "Ask Sentinel - the safety copilot (Innovation + UX)", "6:15 - 6:45", [
    "Switch to the Ask Sentinel tab.",
    "Click a suggested question ('Which permits are active in the plant?').",
    "Point at the answer card: the plain-language explanation, the exact SQL shown in a "
    "code block, and the real result rows underneath.",
], "Any operator can just ask. The copilot translates the question into a read-only SQL "
   "query over the live plant database, shows you that query for full transparency, and "
   "answers from the real rows. It never invents a fact: if it is not in the database, it "
   "is not in the answer. Fully offline it falls back to deterministic query templates, so "
   "nothing on this screen needs the cloud.")

scene(7, "Permits, compliance and CAPA (Regulatory coverage)", "6:45 - 7:30", [
    "Switch to Permits: show the SIMOPS conflict card with the 'Why this conflicts' line "
    "and the permit Gantt timeline.",
    "Switch to Compliance: show 100% pattern coverage, the exact statute sentences quoted "
    "in the audit table, ask the corpus a question (click a suggested query), and scroll "
    "the CAPA cards with their Created -> Assigned -> In Progress -> Completed trackers.",
], "The permit intelligence agent catches the co-issuance mistakes that precede fatal "
   "incidents: hot work authorised next to line breaking, with the exact reason and the "
   "OISD clause. The compliance auditor proves every detection pattern is backed by a "
   "statutory clause: OISD, Factories Act, DGMS, quoted verbatim, and it raises corrective "
   "action workflows automatically, before an audit finds the gap.")

scene(8, "Emergency response - the first ten minutes (Business impact)", "7:30 - 8:10", [
    "Switch to Response, select the top CRITICAL alert.",
    "Scroll once through the generated package: evacuation plan with named headcount, "
    "muster choice, isolation checklist with regulatory basis, timed multi-channel "
    "call-out, frozen evidence snapshot, preliminary incident report.",
    "Click 'Download incident report' and show the .md file landing - one click from "
    "detection to a document ready for the statutory notification.",
], "In a real gas release, the first ten minutes decide who goes home. The orchestrator "
   "compresses those minutes from chaos to coordination: who is at risk - and look, not a "
   "count, but names from the roster, because in an emergency 'seven workers' is not an "
   "abstraction, it is seven people - where they assemble, what gets isolated and under which "
   "regulation, who gets called at T plus zero, and a preliminary incident report ready for "
   "the Chief Inspector of Factories, with the sensor evidence frozen for the enquiry.")

scene(9, "The numbers and the generality proof (Business impact + Scalability)", "8:10 - 9:15", [
    "Switch to Compound Risk. Point at the four KPIs: Fusion FNR 0% (5/5 detected), "
    "Baseline FNR 80% (1/5), Median lead 70 min vs 10, Verifier downgrades 2.",
    "Point at the Plant Risk Index chart: the risk level the plant lived through across "
    "24 hours, every alert a clickable dot, thresholds as dashed lines.",
    "Scroll to 'Suppressed and Downgraded Incidents' and show one downgrade flow.",
    "Scroll to the pattern library framing panels (library = knowledge, AI = decision).",
    "Then prove generality fast: open the plant picker and switch to Oil and Fuels "
    "Terminal; the whole dashboard rebuilds for a different industry. Mention the "
    "Template Builder and Data Studio tabs (own plant in 15 seconds from a form, or from "
    "a CSV export; the TEP benchmark plant is bundled).",
], "Now the metric that actually saves lives. On identical data with labelled ground "
   "truth, the single-sensor baseline missed four of five hazardous scenarios: an 80% "
   "false negative rate. Fusion missed none, with a median lead of 70 minutes before the "
   "critical threshold. Seventy minutes is not a statistic. Seventy minutes is enough time "
   "to walk every worker out of the building twice, close the permits, and make the "
   "explosion never happen. And because judges should distrust perfect numbers: here are the "
   "two alerts the system chose NOT to escalate, downgraded by the Verifier with cited "
   "calibration evidence, at zero cost in missed hazards. Our benchmark harness replays "
   "22 scenarios across 6 plants and 144 plant-hours: 22 detected, zero false negatives, "
   "zero false alarms. And none of this is hardcoded to steel: switch the plant and the "
   "same engine, the same patterns, the same agents rebuild for a fuels terminal, a "
   "chemical works, an LPG bottling plant, or your own CSV upload.")

scene(10, "The close", "9:15 - 9:30", [
    "Return to the Plant Twin tab with the incident visible.",
], "Behind every one of those 6,500 deaths a year, there was data that nobody connected. "
   "That is the pattern that kills: data present, but unacted upon. Sentinel-X connects "
   "what plants already own, explains every decision it makes, has the discipline to say "
   "no when the evidence says no, and buys the one thing that no money can buy after an "
   "explosion: time before it. (pause) We did not build this to win a hackathon. We built "
   "it because somewhere right now, in some plant's data, the next Visakhapatnam is "
   "quietly assembling - and this time, something should be watching. Sentinel-X. Zero "
   "harm, by design.")

# ---------------- Judging criteria mapping ----------------
h1("Judging criteria coverage map (say these words on camera)")
para("The official weights, and exactly where the video earns each one:", color=DIM)

tbl = doc.add_table(rows=1, cols=4)
tbl.style = "Light Grid Accent 3"
hdr = tbl.rows[0].cells
for i, htxt in enumerate(["Criterion (weight)", "What the judges must see", "Scene", "Key line to say"]):
    hdr[i].paragraphs[0].add_run(htxt).bold = True
rows = [
    ("Innovation (25%)",
     "Compound-risk fusion that fires when every individual sensor is silent; adversarial "
     "Verifier with burden-of-proof asymmetry; interactive What-If Simulator (untick a "
     "condition, CRS recomputes live); evidence-based confidence and counterfactuals; "
     "suppressed-incidents view ('the system saying no'); Ask Sentinel copilot.",
     "2, 3, 6b, 9",
     "No single sensor is in alarm. Three safe-looking facts that are lethal together."),
    ("Business Impact (25%)",
     "FNR 80% -> 0% on identical data; 70 min median lead PLUS the live Predictive Watch "
     "(time-to-alarm forecast per sensor); first-ten-minutes response package with one-click "
     "downloadable incident report; CAPA before audits; grounded in the real Visakhapatnam "
     "case and DGFASLI 6,500 fatalities context.",
     "1, 2, 8, 9",
     "The metric that saves lives: baseline missed 4 of 5; fusion missed none, 70 minutes early."),
    ("Technical Excellence (20%)",
     "Eleven-agent pipeline; deterministic safety core (LLM never decides risk); live "
     "streaming with DVR and one-endpoint SCADA/MQTT ingress; text-to-SQL copilot restricted "
     "to read-only queries with the SQL shown; RAG with verbatim citations; benchmark harness "
     "(22/22, 0 FP over 144h); real SKAB data ingested.",
     "5, 6, 6b, 9",
     "Silencing requires proof; alerting does not. The score is arithmetic, not vibes."),
    ("Scalability (15%)",
     "One engine, seven plants across industries; plant switch live on camera; Template "
     "Builder (no code), JSON templates, CSV ingest in Data Studio; upload-your-own geomap "
     "with zone alignment; per-plant metrics recomputed from ground truth.",
     "4, 9",
     "Switch the plant and the same engine rebuilds for a different industry. Nothing is hardcoded."),
    ("User Experience (15%)",
     "Explain-This-Alert drawer with the What-If Simulator; workflow strip on every alert; "
     "confidence and uncertainty stated plainly; Plant Risk Index chart with clickable alert "
     "dots; natural-language Ask Sentinel; hover definitions on every term; animated twin "
     "with evacuating workers; DVR scrubbing; light and dark themes; health chip 'Feeds 18/18'.",
     "2, 3, 6b, 9",
     "A manager's first question is why. Every alert answers it before they ask."),
]
for r in rows:
    c = tbl.add_row().cells
    for i, v in enumerate(r):
        c[i].text = v
        for p in c[i].paragraphs:
            for run in p.runs: run.font.size = Pt(9.5)

# ---------------- Evaluation focus checklist ----------------
h1("Problem statement 'Evaluation Focus' checklist")
para("Problem 1 names five evaluation foci. Tick each one explicitly in the video:", color=DIM)
bullets([
    "Compound risk detection accuracy vs single-sensor baselines: Scene 9 KPI cards and the "
    "per-scenario table (fusion T-45m to T-80m vs MISSED). Both engines ran on the identical stream.",
    "Prediction lead time before incident threshold: median 70 minutes vs 10 for baseline; "
    "per-scenario leads are in the same table, recomputed from labelled ground truth timestamps.",
    "Geospatial evidence quality: Scene 4 (labelled sensors, hazard footprint, routed evacuation "
    "on real geography, user-uploaded real maps with zone alignment).",
    "Regulatory compliance coverage (OISD / Factory Act / DGMS): Scene 7 (100% pattern coverage, "
    "verbatim quoted clauses, RAG search, CAPA workflows).",
    "Demonstrated reduction in false negative rate: 80% -> 0% is the headline; the suppressed-"
    "incidents section proves it was not bought with false alarms (0 FP across the 144h benchmark).",
])

# ---------------- PS build areas ----------------
h1("Problem statement build areas: all six are in the product")
bullets([
    "Compound Risk Detection Engine -> the Risk Fusion agent + pattern library (P-01 to P-05), Scenes 2 and 3.",
    "Geospatial Safety Heatmap -> Geo Map tab with dynamic risk zones, worker locations, permit overlaps, Scene 4.",
    "Incident Pattern Intelligence (RAG) -> pattern archetypes from real incidents + the regulatory corpus search, Scenes 3 and 7.",
    "Digital Permit Intelligence Agent -> SIMOPS conflict detection with cited clauses, Scene 7.",
    "Emergency Response Orchestrator -> full first-ten-minutes package, Scene 8.",
    "Quality & Compliance Audit Agent -> coverage audit + auto-raised CAPA with workflow states, Scene 7.",
    "Suggested technologies all present: multi-agent system, geospatial analytics, RAG, CCTV "
    "analytics agent, IoT/SCADA ingress (live push endpoint), knowledge graph of "
    "equipment-permit-risk relationships (the plant context graph).",
])

# ---------------- Recovery ----------------
h1("Recovery moves while recording")
bullets([
    "Drawer will not open on click: use the deep link /?alert=9 in a spare tab.",
    "Live tab shows no data: click Start stream in the Input section, wait 3 seconds.",
    "Incident not visible on the twin: drag the replay slider to about 21:00 sim time.",
    "Server dead: rerun uvicorn from the .venv, refresh; all data is on disk, nothing is lost.",
    "Any tab looks stale after switching plants: hard refresh (Ctrl+F5) keeps the same plant via the URL.",
    "Record scenes separately and cut them together; every scene starts from a tab click, so retakes are cheap.",
])

para("")
para("Deliverables status: Working prototype (running), Architecture diagram "
     "(ARCHITECTURE.md, mermaid), Presentation deck (build from DEMO.md beats), Demo video "
     "(this script). Benchmark evidence: output/benchmark_report.md.", italic=True, color=DIM)

out = r"C:\Users\ASUS\Downloads\sentinel-x\Sentinel-X_Demo_Video_Script.docx"
doc.save(out)
print("saved:", out)
