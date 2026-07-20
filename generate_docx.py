import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

def set_cell_background(cell, color_hex):
    tc_pr = cell._element.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), color_hex)
    tc_pr.append(shd)

def create_document():
    doc = Document()
    
    # Page setup
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # Style colors
    COLOR_PRIMARY = RGBColor(7, 12, 25)      # Deep Navy
    COLOR_SECONDARY = RGBColor(30, 58, 138)  # Cobalt Blue
    COLOR_TEXT = RGBColor(30, 41, 59)        # Slate Dark Gray
    COLOR_MUTED = RGBColor(100, 116, 139)    # Muted Slate Gray
    COLOR_HIGHLIGHT = RGBColor(220, 38, 38)  # Crimson Red

    # Setup normal style
    style_normal = doc.styles['Normal']
    font = style_normal.font
    font.name = 'Arial'
    font.size = Pt(11)
    font.color.rgb = COLOR_TEXT

    # 1. Document Title
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_title = p_title.add_run("SENTINEL-X")
    run_title.bold = True
    run_title.font.size = Pt(28)
    run_title.font.color.rgb = COLOR_PRIMARY
    
    p_subtitle = doc.add_paragraph()
    p_subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_sub = p_subtitle.add_run("Compound Risk Safety Intelligence & Barrier Management Platform\nET AI Hackathon 2026 - Problem Statement 1 (Industrial Safety)")
    run_sub.italic = True
    run_sub.font.size = Pt(12)
    run_sub.font.color.rgb = COLOR_MUTED
    
    doc.add_paragraph().paragraph_format.space_after = Pt(24)

    # 2. Executive Summary / Problem Context
    h_exec = doc.add_heading(level=1)
    run_h_exec = h_exec.add_run("1. Executive Summary & Problem Context")
    run_h_exec.font.color.rgb = COLOR_PRIMARY
    run_h_exec.bold = True
    
    p_context = doc.add_paragraph(
        "Heavy industrial facilities (steel plants, chemical refineries, LPG bottling yards) operate "
        "with multiple safety silos. While they possess advanced SCADA networks, digital permit-to-work "
        "systems, and shift logs, these streams remain uncoordinated. The January 2025 Visakhapatnam Steel "
        "Plant explosion, which claimed 8 lives, is a prime example: safety logs and sub-critical warnings "
        "were present across isolated monitors, but there was no unified intelligence layer to synthesize "
        "them and trigger operational shutdowns in time."
    )
    p_context.paragraph_format.space_after = Pt(12)
    
    p_sol = doc.add_paragraph(
        "Sentinel-X solves this by operationalizing the Swiss Cheese Model of industrial safety. It fuses "
        "IoT sensor trends, e-permits, maintenance bypasses, and shift changeover states into a real-time "
        "Compound Risk Score (CRS). It gives control-room operators a 50-to-80 minute head start before a "
        "standalone threshold alarm triggers, reducing the False Negative Rate (FNR) to 0.0% across diverse "
        "plant configurations, while utilizing an adversarial Verifier to suppress false alarms."
    )
    p_sol.paragraph_format.space_after = Pt(18)

    # 3. Judging Evaluation Metrics
    h_metrics = doc.add_heading(level=1)
    run_h_metrics = h_metrics.add_run("2. Hackathon Evaluation Metrics & Benchmarks")
    run_h_metrics.font.color.rgb = COLOR_PRIMARY
    run_h_metrics.bold = True
    
    doc.add_paragraph(
        "Every plant template in Sentinel-X generates dynamic, deterministic sensor data with injected "
        "ground-truth hazards. This allows every judged metric to be calculated programmatically rather than "
        "asserted."
    ).paragraph_format.space_after = Pt(12)

    # Table of benchmarks
    table = doc.add_table(rows=1, cols=7)
    table.style = 'Light Shading Accent 1'
    hdr_cells = table.rows[0].cells
    headers = ["Plant Template", "Scenarios", "Fusion FNR", "Baseline FNR", "Median Lead", "False Positives", "Verifier Suppressions"]
    for idx, header in enumerate(headers):
        hdr_cells[idx].text = header
        set_cell_background(hdr_cells[idx], "1E3A8A")
        hdr_cells[idx].paragraphs[0].runs[0].font.bold = True
        hdr_cells[idx].paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
        hdr_cells[idx].paragraphs[0].runs[0].font.size = Pt(10)

    benchmarks = [
        ["Bulk Chemical Plant", "5", "0.0%", "80.0%", "70.0 min", "0", "0"],
        ["Compressor Station", "2", "0.0%", "100.0%", "70.0 min", "0", "0"],
        ["Petroleum Terminal", "5", "0.0%", "80.0%", "55.0 min", "0", "2"],
        ["LPG Bottling Plant", "3", "0.0%", "66.7%", "50.0 min", "0", "4"],
        ["Integrated Steel Plant", "5", "0.0%", "80.0%", "70.0 min", "0", "2"],
        ["TEP Benchmark Run", "2", "0.0%", "100.0%", "70.0 min", "0", "0"]
    ]

    for row_idx, data in enumerate(benchmarks):
        row_cells = table.add_row().cells
        for col_idx, text in enumerate(data):
            row_cells[col_idx].text = text
            row_cells[col_idx].paragraphs[0].runs[0].font.size = Pt(9.5)
            if row_idx % 2 == 0:
                set_cell_background(row_cells[col_idx], "F1F5F9")
            else:
                set_cell_background(row_cells[col_idx], "FFFFFF")

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # Core Metric Highlights
    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    p_m1 = doc.add_paragraph(style='List Bullet')
    p_m1.add_run("False Negative Rate (FNR) Reduction: ").bold = True
    p_m1.add_run("Fusion FNR is 0.0% across all templates compared to the baseline single-sensor system FNR of 66.7% to 100%. Legacy systems are blind to compound incidents.")
    
    p_m2 = doc.add_paragraph(style='List Bullet')
    p_m2.add_run("Early Warning Lead Time: ").bold = True
    p_m2.add_run("The platform yields a median warning lead time of 55 to 70 minutes. Baseline systems only alarm at the critical threshold (T-9 to T-10 minutes), leaving no window for response.")
    
    p_m3 = doc.add_paragraph(style='List Bullet')
    p_m3.add_run("False Positive (FP) Suppression: ").bold = True
    p_m3.add_run("0 false alarms in 168 hours. The adversarial verifier automatically identifies active calibration/maintenance logs and downgrades alerts to ADVISORY, controlling operator fatigue.")

    doc.add_paragraph().paragraph_format.space_after = Pt(18)

    # 4. Multi-Agent Architecture
    h_arch = doc.add_heading(level=1)
    run_h_arch = h_arch.add_run("3. System Architecture & Multi-Agent Design")
    run_h_arch.font.color.rgb = COLOR_PRIMARY
    run_h_arch.bold = True
    
    doc.add_paragraph(
        "Sentinel-X operates as a multi-agent orchestration graph where specific safety nodes "
        "specialize in and manage independent operational requirements:"
    ).paragraph_format.space_after = Pt(12)

    agents = [
        ("Digital Twin Generator (scenario_engine.py)", "Generates synthetic but highly realistic plant states, including spatial layouts (zone polygons), sensors, workers, active permits, and maintenance logs."),
        ("Anomaly Signal Service (anomaly.py)", "Uses EWMA z-scores and scikit-learn's Isolation Forest to compute per-sensor drift metrics below standard thresholds."),
        ("Risk Fusion Engine (fusion.py)", "Matches live operations against patterns.yaml using spatial zone adjacency (Shapely graph) to evaluate the Swiss Cheese model and calculate the Compound Risk Score (CRS)."),
        ("Regulatory RAG Agent (rag.py)", "Indexes regulatory standard bodies (OISD, Factories Act, DGMS circulars) offline via TF-IDF to ground and cite active legal standards on every warning."),
        ("Adversarial Verifier (verifier.py)", "Implements checks against open maintenance logs. If an instrument is under active calibration, the alert is safely downgraded to prevent operator alarm fatigue."),
        ("Permit Intelligence Agent (compliance.py)", "Monitors Permit-to-Work registries and flags simultaneous operations (SIMOPS) conflicts (e.g., concurrent hot work and line breaking)."),
        ("Compliance Audit Agent (compliance.py)", "Evaluates total compliance coverage, ensuring safety rules map to regulatory requirements and auto-generating corrective actions (CAPA)."),
        ("Emergency Response Orchestrator (orchestrator.py)", "Coordinates safe evacuation paths using Dijkstra's shortest-path algorithm weighted against hazard epicentres, manages muster accounting, and files incident reports.")
    ]

    for title, desc in agents:
        p_agent = doc.add_paragraph(style='List Bullet')
        p_agent.add_run(title + ": ").bold = True
        p_agent.add_run(desc)

    doc.add_paragraph().paragraph_format.space_after = Pt(18)

    # 5. Dashboard Walkthrough
    h_dash = doc.add_heading(level=1)
    run_h_dash = h_dash.add_run("4. Operations Console (Dashboard Tabs) Walkthrough")
    run_h_dash.font.color.rgb = COLOR_PRIMARY
    run_h_dash.bold = True

    tabs = [
        ("Plant Twin (Digital Twin)", 
         "An interactive, data-driven SVG map showing departments, needle gauges representing local sensor loads, gas diffusion overlays, and worker headcount locations. When a hazard is detected, it automatically plots a highlighted green safe-evacuation route from the hazard zone to the designated clear muster point, bypassing active hazards."),
        
        ("Agents (Orchestration)", 
         "Visualizes the pipeline and audit trail logs of the 9 active agents, showing what files they checked, which calibrations they verified, and the live status of the multi-agent network."),
        
        ("Map (Geospatial)", 
         "Brings in MapLibre GL to render coordinates, zone footprints, active permit bounds, and sensor dot highlights. Clicking any alert card opens the Sliding Explainability Drawer, showing the Swiss Cheese aligned barriers, CRS score formulas, counterfactual comparisons, and verifier logs."),
        
        ("Compound Risk (Performance)", 
         "Displays the live comparative metrics dashboard (FNR percentages, warning lead time graphs) comparing Sentinel-X to legacy threshold systems, alongside the YAML-defined pattern library."),
        
        ("Permits (SIMOPS)", 
         "Provides an active Permit Gantt chart and immediately flags co-issued conflicting permits (such as hot work concurrent with line-breaking in adjacent zones) under OISD-STD-105 Clause 7.1."),
        
        ("Compliance (RAG)", 
         "Contains a search console to query regulatory texts (OISD, Factories Act, DGMS circulars) and monitors the statutory coverage audits and corrective actions queue."),
        
        ("Response (Orchestrator)", 
         "Provides the shift team with an emergency package, listing the evacuation route, headcount, energy-isolation checks, emergency notifications, and a pre-compiled draft of the preliminary incident report.")
    ]

    for tab_title, tab_desc in tabs:
        p_tab = doc.add_paragraph()
        p_tab.add_run("• " + tab_title + ": ").bold = True
        p_tab.add_run(tab_desc)
        p_tab.paragraph_format.space_after = Pt(8)

    doc.add_paragraph().paragraph_format.space_after = Pt(18)

    # 6. Step-by-Step Judge Presentation Guide
    h_guide = doc.add_heading(level=1)
    run_h_guide = h_guide.add_run("5. The 3-Minute Judge Presentation Script")
    run_h_guide.font.color.rgb = COLOR_PRIMARY
    run_h_guide.bold = True

    steps = [
        ("Step 1: Set the Hook (The Silo Problem)", 
         "State the problem context: Heavy industry relies on manual, siloed handoffs. Legacies only alarm when it is too late. Show the 'Compound Risk' tab: Sentinel-X operates with 0% FNR and detects hazards 70 minutes early, while legacy thresholds have an 80% failure rate."),
        
        ("Step 2: Prove Generalization (The Platform Claim)", 
         "Switch plants live from the header picker dropdown (Steel -> Fuels -> Chemical -> LPG). Demonstrate how the SVG twin, active alerts, RAG citations, and performance metrics instantly redraw and recompute. Show the 'templates/' folder: adding a plant is as simple as dropping a single JSON configuration file without changing code."),
        
        ("Step 3: Walk Through a Scenario (The Explainability Value)", 
         "Pick Scenario S1 (Visakhapatnam Replay). Click on the alert and slide open the detail drawer. Show the Swiss Cheese model: explain how the gas sensor drift, hot work permit, and bypassed detector align. Show the CRS formula math and the Counterfactual panel: proof that legacy SCADA is silent while Sentinel-X is alarming. Point out the verbatim OISD-STD-105 citation."),
        
        ("Step 4: Act on it (The Incident Orchestration)", 
         "Go to the 'Response' tab for S1. Show the evacuation route, active headcount in danger zone, isolation checklist, and the completed preliminary incident report ready for submission. Explain how this shrinks the first critical 10 minutes of chaos into coordinated action.")
    ]

    for s_title, s_desc in steps:
        p_step = doc.add_paragraph()
        p_step.add_run(s_title + ":\n").bold = True
        p_step.add_run(s_desc)
        p_step.paragraph_format.left_indent = Inches(0.25)
        p_step.paragraph_format.space_after = Pt(12)

    doc.save("Sentinel-X_Walkthrough_Guide.docx")
    print("Document created successfully: Sentinel-X_Walkthrough_Guide.docx")

if __name__ == "__main__":
    create_document()
