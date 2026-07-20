"""Optional LLM layer (Anthropic API) for alert narratives and incident reports.

Design rule: the LLM NEVER decides risk and NEVER writes citations - the
deterministic fusion core does. The LLM turns structured alert objects into
operator-readable language. With no ANTHROPIC_API_KEY set (or no network),
templates are used and the demo is byte-identical in structure - the offline
canned mode that keeps the pitch alive if venue wifi dies.

Enable: pip install anthropic && export ANTHROPIC_API_KEY=sk-ant-...
"""
import os


class Narrator:
    def __init__(self):
        self.client = None
        key = os.environ.get("ANTHROPIC_API_KEY")
        if key:
            try:
                import anthropic
                self.client = anthropic.Anthropic()
                print("[llm] Anthropic narration enabled.")
            except Exception as e:  # missing pkg / bad key -> silent fallback
                print(f"[llm] falling back to templates ({e.__class__.__name__}).")
        else:
            print("[llm] no ANTHROPIC_API_KEY - using template narration (offline mode).")

    def narrate(self, pat, contributing, counterfactual, citation):
        template = (f"COMPOUND RISK - {pat['name']} ({pat['pattern_id']}; "
                    f"archetype: {pat['incident_reference']}). "
                    f"Contributing: " +
                    "; ".join(f"{c['type']} {c.get('id','')} in {c.get('zone','')}"
                              for c in contributing) + ". " +
                    counterfactual["statement"] +
                    (f" Regulatory basis: {citation.get('standard','')} "
                     f"clause {citation.get('clause','')}." if citation else ""))
        if not self.client:
            return template
        try:
            msg = self.client.messages.create(
                model="claude-sonnet-4-6", max_tokens=250,
                messages=[{"role": "user", "content":
                           "Rewrite this industrial safety alert as 2-3 crisp sentences for a "
                           "control-room operator. Keep every ID, number and clause reference "
                           f"exactly as given. Do not add facts.\n\n{template}"}])
            return msg.content[0].text.strip()
        except Exception:
            return template
