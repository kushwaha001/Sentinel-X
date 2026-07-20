# Builds Sentinel-X_Presentation_Deck_Guide.docx: exactly what each PPT slide
# should contain, which screenshot to use, and what to say over it.
from docx import Document
from docx.shared import Pt, RGBColor

ACCENT = RGBColor(0x0F, 0x76, 0x6E)
DIM = RGBColor(0x47, 0x55, 0x69)

doc = Document()
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(10.5)

def h1(t):
    p = doc.add_heading(t, level=1)
    for r in p.runs: r.font.color.rgb = ACCENT

def para(t, bold=False, italic=False, color=None, size=None):
    p = doc.add_paragraph(); r = p.add_run(t)
    r.bold = bold; r.italic = italic
    if color: r.font.color.rgb = color
    if size: r.font.size = Pt(size)

def bullets(items):
    for i in items: doc.add_paragraph(i, style="List Bullet")

def slide(num, title, crit, content, visual, note):
    p = doc.add_heading(f"Slide {num}: {title}", level=2)
    for r in p.runs: r.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
    para(f"Judging criterion: {crit}", italic=True, color=DIM, size=9.5)
    para("ON THE SLIDE:", bold=True, color=DIM, size=9.5)
    bullets(content)
    para("VISUAL:", bold=True, color=DIM, size=9.5)
    para(visual)
    para("SPEAKER NOTE (roughly 25 seconds):", bold=True, color=DIM, size=9.5)
    para(note, italic=True)

t = doc.add_heading("SENTINEL-X - Presentation Deck Guide", level=0)
for r in t.runs: r.font.color.rgb = ACCENT
para("What every slide of the PPT must contain. 12 slides, about 7 minutes of talking. "
     "Build it in this order and do not add slides: judges reward density, not length.",
     color=DIM)

h1("Design rules (apply to every slide)")
bullets([
    "Dark theme throughout, matching the product: background #070c19, accent teal #14b8a6, text near-white. The deck should look like it shipped with the software.",
    "One idea per slide. If a slide needs two sentences of explanation, split it.",
    "Big numbers set huge (120pt+): 8, 6500, 80% -> 0%, 70 min. Numbers are the slide; words are the caption.",
    "Screenshots come from the running product at http://localhost:8000 (F11 full-screen, dark theme, steel plant selected). Never stretch a screenshot; crop it.",
    "Font: Inter or Plus Jakarta Sans for text, JetBrains Mono for numbers and code.",
    "No stock photos, no clip art, no bullet walls. Maximum 5 bullets anywhere.",
    "Bottom-right of every slide: small Sentinel-X wordmark + slide number.",
])

h1("The 12 slides")

slide(1, "Title - Sentinel-X", "First impression",
 ["SENTINEL-X (large wordmark)",
  "AI-Powered Industrial Safety Intelligence for Zero-Harm Operations",
  "ET AI Hackathon 2026 - Problem Statement 1",
  "Team name + your name"],
 "Full-bleed screenshot of the Plant Twin during the incident (fire animation, red rings, "
 "evacuation route visible), darkened 40% so the title reads over it. Capture: open "
 "/?theme=dark#twin, drag the replay slider to ~21:00 sim time, F11, screenshot.",
 "Good evening. Before I tell you what we built, I want to tell you about a morning in "
 "January 2025.")

slide(2, "The morning it failed", "Business Impact - the human stake",
 ["8 - workers killed at Visakhapatnam Steel Plant, January 2025 (set the 8 at 150pt)",
  "The plant HAD gas detectors. HAD permits. HAD SCADA.",
  "The warning existed in the data. Nothing connected it in time."],
 "Almost empty slide: the giant number 8, three short lines under it. No image. Silence "
 "does the work here.",
 "Eight workers died in a plant where every safety system was working. The data knew. "
 "The systems did not talk. Pause two seconds before advancing.")

slide(3, "This is a pattern, not an accident", "Business Impact - market size of the pain",
 ["6,500+ fatal industrial accidents in India every year (DGFASLI, FY2023)",
  "60% of large facilities coordinate safety tools by MANUAL HANDOFF (FICCI 2024)",
  "The gap is not technology. It is the intelligence BETWEEN the technologies."],
 "Three stat cards in a row, teal accents. Optionally a faint India map behind.",
 "This repeats across Indian heavy industry: data present, but unacted upon. That exact "
 "phrase is in the problem statement, and it is the phrase our whole product answers.")

slide(4, "The idea: catch the alignment, not the alarm", "Innovation",
 ["Accidents are never one failure: they are 3 or 4 safe-looking facts aligning (Swiss cheese model)",
  "Gas at 57% of alarm + hot work next door + detector bypassed = every sensor 'green', plant lethal",
  "Sentinel-X fuses sensors + permits + maintenance + shifts + CCTV into one Compound Risk Score",
  "CRS = worst trend x pattern weight x confluence bonus - arithmetic, not vibes"],
 "Screenshot of the Swiss Cheese Barrier Alignment from the alert drawer (open /?alert=9, "
 "crop the barrier row with the red risk line passing through the holes).",
 "No single sensor would ever fire here. That is the whole point: the baseline system in "
 "every plant today stays silent through this slide.")

slide(5, "Architecture: eleven agents, one deterministic core", "Technical Excellence",
 ["Pipeline: Ingest -> CCTV -> Anomaly (EWMA z + IsolationForest) -> Fusion -> RAG -> Verifier -> Permits -> Compliance -> Orchestrator -> Copilot -> Narrator",
  "Safety decisions are deterministic code; the LLM narrates but NEVER decides risk",
  "Offline-first: SQLite, CPU-only, no cloud dependency on the safety path",
  "One integration point for real plants: POST /api/live/push (OPC-UA / MQTT bridge)"],
 "Recreate the pipeline as a horizontal flow of 11 labelled chips (copy the layout from "
 "the product's Agents tab, or screenshot ARCHITECTURE.md's mermaid diagram).",
 "Everything that decides whether people evacuate is reproducible arithmetic with seed 42. "
 "Judges can rerun our numbers and get byte-identical results.")

slide(6, "Every alert explains itself", "Innovation + User Experience",
 ["'Why was this alert generated?' - evidence checklist, colour-coded by source",
  "Confidence is COMPUTED from corroborating sources, never asserted",
  "Counterfactual: close the bypass -> CRS 0.97 falls to 0.52 -> no alert",
  "What-If Simulator: untick a condition, watch the score collapse live",
  "It even states what it does NOT know: 'second detector not yet confirming'"],
 "Screenshot of the Explain drawer (/?alert=9): crop from 'Why was this alert generated?' "
 "through the three-number header (CRS / Confidence / Evidence).",
 "A refinery manager's first question is why. Our answer is a panel, not a promise. No "
 "operator has to trust a black box with other people's lives.")

slide(7, "The AI that says NO", "Innovation - the slide judges will not expect",
 ["Adversarial Verifier: it may silence an alert ONLY by citing evidence (e.g. open calibration orders on every contributing sensor)",
  "2 would-be alerts downgraded, with the work orders named",
  "Cost of those suppressions: ZERO missed hazards",
  "Silencing requires proof. Alerting does not."],
 "Screenshot of the 'Suppressed & Downgraded Incidents' card from the Compound Risk tab "
 "(the downgrade flow chips: Potential pattern -> Verifier checked records -> downgraded).",
 "Everyone shows you what their AI catches. We also show you what it refused to escalate, "
 "and the evidence it cited to earn that refusal. That is how you control false alarms "
 "without ever buying them with missed hazards.")

slide(8, "The numbers", "Business Impact - the headline",
 ["Missed hazardous scenarios: baseline 80% -> Sentinel-X 0% (same data, labelled ground truth)",
  "Median warning: 70 minutes before critical (baseline: 10)",
  "Benchmark harness: 22/22 scenarios detected, 0 false alarms, 144 plant-hours, 6 plants",
  "Every number recomputed from ground-truth timestamps - nothing asserted"],
 "Left: the FNR comparison bars screenshot from the Compound Risk tab. Right: the Plant "
 "Risk Index chart. The 80% -> 0% transition should be the biggest text on the slide.",
 "Seventy minutes is not a statistic: it is enough time to walk everyone out twice and "
 "make the explosion never happen.")

slide(9, "One engine, any plant", "Scalability",
 ["7 plants running today: steel, fuels terminal, chemical, LPG bottling, compressor, TEP, SKAB (real data)",
  "Bring your own plant 3 ways: form Builder (15 s), JSON template, CSV upload (Data Studio)",
  "Upload a Google Maps screenshot -> drag zones onto real buildings -> routing rewires",
  "Identical engine, identical patterns; metrics recomputed per plant"],
 "Grid of 4 small screenshots: the plant picker open, the Template Builder form, Data "
 "Studio, and a geomap with an uploaded basemap.",
 "Nothing is hardcoded to our demo plant. In the live demo I will switch industries in "
 "front of you and the entire dashboard rebuilds in one second.")

slide(10, "Live, integrated, and honest about it", "Technical Excellence",
 ["Live streaming twin with DVR rewind (the Visakhapatnam replay, minute by minute)",
  "CCTV agent: occupancy, PPE, intrusion events (production path: RTSP + YOLO, same schema)",
  "Ask Sentinel: plain-language questions -> read-only SQL, shown for transparency",
  "Real public dataset ingested end-to-end: SKAB (Skoltech industrial testbed)"],
 "Screenshot of the Live Twin: twin on the left mid-incident, sensor stream + operational "
 "events feeds visible on the right, DVR bar at the bottom.",
 "This is not a slideshow product. Everything on this slide is running and clickable, and "
 "where we simulate - like CCTV detections - the UI says so out loud.")

slide(11, "What it takes to deploy", "Business Impact + Scalability - the credibility slide",
 ["Reads what plants already have: sensor historians, PTW systems, CMMS, rosters, cameras",
  "Compliance-native: OISD / Factories Act / DGMS clauses cited verbatim on every alert; CAPA auto-raised",
  "Path: 1) shadow mode on historian data 2) live alongside SCADA 3) response orchestration",
  "Roadmap: OPC-UA connector pack, edge CV, multi-site fleet view"],
 "Simple 3-step deployment timeline graphic. Keep it quiet and confident, no screenshots.",
 "We do not ask a plant to replace anything. We ask for read access to what they already "
 "own, and we hand back the layer that was missing at Visakhapatnam.")

slide(12, "Close", "The memory they leave with",
 ["Data present, but unacted upon - never again.",
  "SENTINEL-X - Zero harm, by design.",
  "Live demo: [your URL] · GitHub: [your repo]"],
 "Same hero screenshot as slide 1, darkened further; the single line 'Zero harm, by "
 "design.' centred.",
 "Somewhere right now, in some plant's data, the next Visakhapatnam is quietly assembling. "
 "This time, something should be watching. Thank you.")

h1("Screenshot capture checklist (do all in one sitting)")
bullets([
    "Server running, dark theme, steel plant. F11 full-screen, 100% browser zoom.",
    "1. Twin mid-incident (slider ~21:00): slides 1 and 12.",
    "2. /?alert=9 drawer: swiss cheese crop (slide 4) + why-panel crop (slide 6).",
    "3. Compound Risk tab: downgrade card (slide 7), FNR bars + risk chart (slide 8).",
    "4. Plant picker open + Builder + Data Studio + geomap: slide 9.",
    "5. Live Twin with both feeds populated: slide 10.",
    "Save all as PNG at full resolution; crop in the slide tool, never resize up.",
])

h1("Q&A appendix slides (have ready, do not present)")
bullets([
    "A1: CRS formula walk-through with the patterns.yaml scoring block.",
    "A2: Benchmark methodology (PRE/POST windows, FP definition) from BENCHMARK.md.",
    "A3: Verifier decision rule (when may it downgrade) from the code docstring.",
    "A4: Data model diagram (tables) from ARCHITECTURE.md.",
    "A5: 'What is real vs simulated' honesty table: real = engine, metrics, SKAB data, "
    "regulatory corpus; simulated = plant telemetry generator, CCTV detections (labelled as such in-product).",
])

out = r"C:\Users\ASUS\Downloads\sentinel-x\Sentinel-X_Presentation_Deck_Guide.docx"
doc.save(out)
print("saved:", out)
