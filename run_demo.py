"""Sentinel-X one-command demo pipeline (multi-template).

    python run_demo.py                 # build EVERY plant template
    python run_demo.py --template fuels # build just one
    python run_demo.py --list           # list templates

For each template: generate -> detect -> fuse (RAG citations + Verifier) ->
baseline -> metrics -> downstream agents (permit / compliance / orchestrator).
Everything is CPU-only and offline; set ANTHROPIC_API_KEY to enable LLM narration.
Then serve the dashboard:  uvicorn api.main:app --port 8000
"""
import argparse
import json

from sentinelx import db
from sentinelx.scenario_engine import generate
from sentinelx.anomaly import load_readings, compute_signals, run_baseline
from sentinelx.rag import RegulatoryRAG
from sentinelx.fusion import FusionEngine, load_patterns
from sentinelx.verifier import Verifier
from sentinelx.llm import Narrator
from sentinelx.metrics import evaluate, print_report
from sentinelx.compliance import ComplianceAuditor, PermitIntelligence
from sentinelx.orchestrator import Orchestrator
from sentinelx.profiles import TEMPLATES, DEFAULT_TEMPLATE


def build_template(key, rag, patterns, llm):
    tpl = TEMPLATES[key]
    print("=" * 78)
    print(f"SENTINEL-X  |  Building template: {key}  ({tpl['name']}, {tpl['site']})")
    print("=" * 78)
    con = db.connect(db.path_for(key))

    generate(con, template=key)                    # 1. digital-twin scenario data
    sig = compute_signals(load_readings(con))      # 2. anomaly signal service
    run_baseline(sig, con)                         # 3. single-sensor baseline (the rival)
    engine = FusionEngine(con, rag=rag)            # 4-5. compound risk fusion + RAG
    engine.run(sig, verifier=Verifier(), llm=llm)
    rep = evaluate(con)                            # 6. judged metrics from ground truth
    print_report(rep)

    # 7. downstream agents
    permit_report = PermitIntelligence(con).conflicts()
    audit = ComplianceAuditor(con, rag, patterns).audit()
    line = "-" * 78
    print(line)
    print(f"Permit Intelligence : {len(permit_report['permits'])} active permits, "
          f"{len(permit_report['conflicts'])} SIMOPS conflict(s) flagged")
    for cf in permit_report["conflicts"]:
        print(f"    - {' x '.join(cf['kinds'])} in {', '.join(cf['zones'])} "
              f"-> {cf['citation']['standard']} cl {cf['citation']['clause']}")
    print(f"Compliance Audit    : {audit['coverage_pct']}% pattern coverage, "
          f"{len(audit['corrective_actions'])} corrective action(s) raised")
    row = con.execute("SELECT * FROM alerts WHERE engine='fusion' AND severity!='ADVISORY' "
                      "ORDER BY ts LIMIT 1").fetchone()
    if row:
        alert = db.rows_to_dicts([row])[0]
        resp = Orchestrator(con, rag=rag).orchestrate(alert)
        ev = resp["evacuation"]
        print(f"Response Orchestrator: {alert['pattern_id']} @ {alert['zone_id']} -> "
              f"evacuate {', '.join(z['zone_id'] for z in ev['affected_zones'])}, "
              f"{ev['headcount']['total_at_risk']} at risk, muster {ev['muster_point']['muster_id']}, "
              f"report {resp['incident_report']['report_id']}")
    print(line)

    out = db.metrics_path_for(key)
    out.write_text(json.dumps(rep, indent=2))
    print(f"metrics saved -> {out}\n")
    return rep


def main():
    ap = argparse.ArgumentParser(description="Sentinel-X multi-template demo pipeline")
    ap.add_argument("--template", "--scenario", dest="template", default=None,
                    help=f"build only this template ({', '.join(TEMPLATES)}); default: build all")
    ap.add_argument("--list", action="store_true", help="list available templates and exit")
    args = ap.parse_args()

    if args.list:
        print("Available plant templates:")
        for k, t in TEMPLATES.items():
            print(f"  {k:10s} {t['name']} ({t['site']}, {t['sector']}) - "
                  f"{len(t['zones'])} zones, {len(t['sensors'])} sensors, {len(t['specs'])} scenarios")
        return

    keys = [args.template] if args.template else list(TEMPLATES)
    for k in keys:
        if k not in TEMPLATES:
            raise SystemExit(f"unknown template '{k}'. Available: {', '.join(TEMPLATES)}")

    rag = RegulatoryRAG()                          # plant-independent; build once
    patterns, _ = load_patterns()
    llm = Narrator()
    summary = {}
    for k in keys:
        rep = build_template(k, rag, patterns, llm)
        summary[k] = rep["summary"]

    print("=" * 78)
    print("ALL TEMPLATES BUILT")
    print("=" * 78)
    for k in keys:
        s = summary[k]
        print(f"  {k:10s} fusion FNR {s['fusion']['FNR_pct']}%  vs  baseline FNR "
              f"{s['baseline']['FNR_pct']}%   median lead {s['fusion']['median_lead_time_min']} min")
    print("\ndashboard -> uvicorn api.main:app --port 8000  (open http://localhost:8000)")
    print("switch plants live from the header picker, or /#twin?plant=fuels")


if __name__ == "__main__":
    main()
