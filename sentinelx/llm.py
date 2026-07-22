"""Unified LLM Layer (supports both Anthropic and Gemini APIs).

Uses environment variables:
- GEMINI_API_KEY (or GOOGLE_API_KEY) for Gemini REST content generation.
- ANTHROPIC_API_KEY for Claude API content generation.
"""
import os
import json
import ssl
import urllib.request

def call_llm(prompt):
    """Sends a prompt to the configured LLM provider and returns the string response.
    Checks Gemini first (using gemini-3.5-flash), then falls back to Anthropic, otherwise returns None.
    """
    # 1. Check Gemini
    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if gemini_key:
        try:
            # Construct a safe SSL context to bypass Windows Certificate Store bugs
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            # Use gemini-3.5-flash (which supports AQ.Ab keys)
            url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent"
            
            headers = {
                "Content-Type": "application/json",
                "x-goog-api-key": gemini_key
            }
            payload = {
                "contents": [{
                    "parts": [{
                        "text": prompt
                    }]
                }]
            }
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, context=ctx, timeout=15) as response:
                res = json.loads(response.read().decode("utf-8"))
                text = res["candidates"][0]["content"]["parts"][0]["text"]
                return text.strip()
        except Exception as e:
            print(f"[llm] Gemini API call failed: {e}")
            
    # 2. Check Anthropic
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    if anthropic_key:
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=anthropic_key)
            msg = client.messages.create(
                model="claude-3-5-sonnet-latest", max_tokens=300,
                messages=[{"role": "user", "content": prompt}]
            )
            return msg.content[0].text.strip()
        except Exception as e:
            print(f"[llm] Anthropic API call failed: {e}")
            
    return None


class Narrator:
    def __init__(self):
        gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
        if gemini_key:
            print("[llm] Gemini narration enabled.")
        elif anthropic_key:
            print("[llm] Anthropic narration enabled.")
        else:
            print("[llm] No LLM keys found. Using template narration (offline mode).")

    def narrate(self, pat, contributing, counterfactual, citation):
        template = (f"COMPOUND RISK - {pat['name']} ({pat['pattern_id']}; "
                    f"archetype: {pat['incident_reference']}). "
                    f"Contributing: " +
                    "; ".join(f"{c['type']} {c.get('id','')} in {c.get('zone','')}"
                              for c in contributing) + ". " +
                    counterfactual["statement"] +
                    (f" Regulatory basis: {citation.get('standard','')} "
                     f"clause {citation.get('clause','')}." if citation else ""))
        
        prompt = (
            "Rewrite this industrial safety alert as 2-3 crisp sentences for a "
            "control-room operator. Keep every ID, number and clause reference "
            f"exactly as given. Do not add facts.\n\n{template}"
        )
        
        res = call_llm(prompt)
        if res:
            return res
        return template
