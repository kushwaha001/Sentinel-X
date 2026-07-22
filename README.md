# Sentinel-X - Compound Risk Intelligence for Zero-Harm Operations

**Sentinel-X** is an AI-powered industrial safety platform that fuses real-time sensor streams, permits-to-work, open maintenance orders, and shift schedule logs into a live compound-risk picture. It detects dangerous combinations of sub-threshold conditions that single-sensor legacy threshold systems miss, providing safety controllers with an early warning hours before a disaster can occur.

Every alert includes automatic explainability, a counterfactual evaluation, and direct statutory grounding with citations from key Indian regulatory standards (such as **OISD-STD-105**, **DGMS Circulars**, and the **Factories Act**).

---

## 👥 Project Team
* **Kanishk Kushwaha** (Project Lead & Core Developer)
* **Malvika Krishna**
* **Ishan**
* **Harsh Raj**

---

## ⚡ Headline Performance Benchmarks
Sentinel-X operates a unified risk engine that generalizes across diverse heavy industries out of the box. Running the demo compiles the metrics for all plants:

| Plant Template | Sentinel-X FNR | Legacy SCADA FNR | Early Warning Lead Time (Median) |
| :--- | :---: | :---: | :---: |
| **Integrated Steel Plant** | **0.0%** | 80.0% | **70 Minutes** |
| **Petroleum Fuels Terminal** | **0.0%** | 80.0% | **55 Minutes** |
| **Bulk Chemical Plant** | **0.0%** | 80.0% | **70 Minutes** |
| **LPG Bottling Plant** | **0.0%** | 66.7% | **50 Minutes** |

* **0.0% False Negative Rate (FNR)**: Sentinel-X detects 100% of compound hazard scenarios (zero missed alerts), whereas legacy SCADA alerts fail on up to 80% of these threats until it is too late.
* **70-Minute Lead Time**: Gives operators a critical safety window to isolate equipment and evacuate workers, compared to the 0-minute warning (instant alarm at threshold breach) of legacy systems.

---

## 📑 The Compound Safety Pattern Library (P-01 to P-05)
Sentinel-X models the **Swiss Cheese Model** of industrial accidents, scanning for the alignment of multiple sub-critical gaps:

* **`P-01`: Hot work near rising hydrocarbon gas with degraded detection**
  * *Archetype*: Coke-oven gas entrapment (Visakhapatnam 2025).
  * *Conditions*: Gas sensor reading trending upwards ($\ge 45\%$) + active hot work permit (welding/cutting sparks) + bypassed gas detector under maintenance.
* **`P-02`: Confined space entry during abnormal process condition**
  * *Archetype*: Vessel entry asphyxiation (DGMS circulars).
  * *Conditions*: Active confined space permit + rising pressure/temperature trend inside the vessel.
* **`P-03`: Shift changeover during open maintenance on critical asset**
  * *Archetype*: Piper Alpha handover gap.
  * *Conditions*: Open critical asset work order + active shift change window ($\pm 30$ mins) + rising sensor temperature trend.
* **`P-04`: Conflicting Simultaneous Operations (SIMOPS)**
  * *Archetype*: Refinery fire.
  * *Conditions*: Hot Work permit active + Line Breaking permit (pipe opening) active in the same or adjacent zone.
* **`P-05`: Multi-point sub-threshold gas co-trend**
  * *Archetype*: Slow LPG/CO accumulation.
  * *Conditions*: Multiple distinct sensors in the same area rising in tandem, even if all remain below individual alarm limits.

---

## 🛠️ System Architecture & Code Layout
```
sentinel-x/
  ├── run_demo.py           # Multi-template data-generation and evaluation pipeline
  ├── requirements.txt      # Project dependencies (FastAPI, OpenCV, Gemini/Anthropic SDKs)
  ├── api/
  │   └── main.py           # FastAPI backend serving digital twin, chat, and metrics
  ├── dashboard/
  │   └── index.html        # 7-tab HTML5 operations console (digital twin, compliance, map)
  ├── sentinelx/
  │   ├── profiles.py       # Plant configurations registry (Steel, Fuels, Chemical, LPG)
  │   ├── scenario_engine.py# Simulation engine generating sensor data & rosters
  │   ├── ingest.py         # Ingestion manager for real sensor CSV datasets
  │   ├── db.py             # SQLite interface (database per plant)
  │   ├── anomaly.py        # Signal trend detection (EWMA z-score + Isolation Forest)
  │   ├── fusion.py         # Risk Fusion engine (graph adjacency pattern matches)
  │   ├── verifier.py       # Adversarial Verifier checking maintenance audit logs
  │   ├── compliance.py     # SIMOPS Permitting & Regulatory RAG auditor
  │   ├── orchestrator.py   # Emergency response checklist & notification compiler
  │   ├── llm.py            # Unified LLM caller (Gemini 3.5 Flash & Anthropic fallback)
  │   ├── cv_processor.py   # OpenCV MobileNet-SSD detector for person-tracking
  │   ├── rag.py            # Local regulatory clause RAG (TF-IDF searcher)
  │   └── patterns.yaml     # The core Swiss-cheese compound risk pattern registry
  └── rag_corpus/
      └── work_permit_standards.txt # Regulatory text corpus for Indian safety standards
```

---

## 🚀 Quick Start Guide (5 Minutes)

### 1. Environment Setup
Requires Python 3.10+.
```bash
# Clone and enter directory
cd sentinel-x

# Create virtual environment
python -m venv .venv
# Activate environment (Windows)
.venv\Scripts\activate
# Activate environment (macOS/Linux)
source .venv/bin/activate

# Install dependencies (CPU-friendly, ~1 minute)
pip install -r requirements.txt
```

### 2. Configure Gemini API Key
Sentinel-X natively supports the new Google Gemini key standard (`AQ.Ab` format). Set the environment variable:
```bash
# Windows (PowerShell)
$env:GEMINI_API_KEY="YOUR_GEMINI_API_KEY"

# macOS/Linux
export GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
```

### 3. Run Pipeline & Start Server
```bash
# Build SQLite databases and recompute metrics for all plant templates
python run_demo.py

# Launch the FastAPI web server
python -m uvicorn api.main:app --port 8000
```
Open **[http://localhost:8000](http://localhost:8000)** in your browser. Switch plants from the dropdown header to witness the same code dynamically render different plant structures, sensor matrices, and safety metrics!

---

## 📺 Guided Pitch & Demo Script (Hackathon Judges)

### **Step 1: The incident (Start on "Live Twin" tab)**
* *Action*: Select the **Steel Plant** template. Drag the scrubber clock back to **08:00 AM**, select **5x Speed**, and click **Play**.
* *Speech*: 
  > "We begin our demo in the control room, monitoring the Integrated Steel Plant. The digital twin compiles our operational floor plan, sensor load needles, and real-time worker count positions. As the replay clock ticks forward, notice that several gas sensors in Zone Z3 and Z1 are shifting from green to orange. 
  >
  > In a conventional control room, no alarm is firing because no single sensor has crossed 100% threshold. But Sentinel-X is already tracking these 'weak signals' compounding in real-time. As we approach 09:30 AM, the Coke Oven Battery turns red. A gas leakage incident is confirmed, and the system instantly draws a green evacuation route that steers workers safely away from the active gas plume toward Muster Point 1."

### **Step 2: The root cause (Switch to "Permits" tab)**
* *Action*: Click on the **Permits** tab. Point to the red **SIMOPS conflict warning** and the Gantt chart.
* *Speech*: 
  > "But why did this incident happen? If we step back to look at procedural safety, we transition to our Permits tab. Here, Sentinel-X reveals that at 03:41 AM, a major Simultaneous Operations (SIMOPS) conflict was authorized: a Line Breaking permit (potential gas release) was issued alongside a Hot Work permit (welding sparks) in the same department. 
  >
  > Under OISD-STD-105 Clause 7.1, these mutually hazardous activities are strictly prohibited from overlapping. By analyzing the permit registry before the incident occurred, Sentinel-X had already identified the hazard before the sensors even began to drift."

### **Step 3: The intelligence (Switch to "Agents" tab)**
* *Action*: Click on the **Agents** tab. Point to the running audit trail logs for the different agents (Fusion Engine, compliance, verifier).
* *Speech*: 
  > "How does the system synthesize all of this data? We navigate to the Agents tab. Sentinel-X operates as a multi-agent safety network. Specific agents handle different streams: the Permit Agent flags SIMOPS violations, the Anomaly Agent tracks sub-threshold sensor drift, the RAG Agent retrieves legal standard clauses, and our Adversarial Verifier audits active maintenance logs to prevent operator alarm fatigue. Nothing is a black box. Each agent posts its transparent audit logs here, showing exactly what evidence was verified."

### **Step 4: Human-AI Collaboration (Switch to "Ask Sentinel" tab)**
* *Action*: Click on the **Ask Sentinel** tab. Type `"how many workers are in coke oven"` or `"what is the active permit list"` and press enter. Show the SQL output and the result table.
* *Speech*: 
  > "To make this system accessible to control-room operators, we have created the Ask Sentinel tab—a natural language safety copilot powered by Gemini. Instead of running complex database lookups under stress, an operator can type a simple question in plain English, like 'how many workers are in coke oven?'. The agent dynamically translates the query into a secure read-only SQL command, executes it on the fly, and prints the exact live roster numbers."

### **Step 5: The Close (Switch to "Compound Risk" tab)**
* *Action*: Scroll to the benchmark chart showing the comparison between Sentinel-X and legacy systems.
* *Speech*: 
  > "By uniting live telemetry, permit intelligence, multi-agent validation, and conversational search, Sentinel-X completely redefines industrial safety. Compared to legacy threshold systems which have an 80% failure rate and alarm only minutes before disaster, Sentinel-X achieves a 0% False Negative Rate and delivers an hour-long warning window to evacuate personnel and isolate equipment. Sentinel-X is safety intelligence that saves lives. Thank you."
