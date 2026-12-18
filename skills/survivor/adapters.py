"""Host connector boundary: narrowly scoped read-only retrieval.

Adapters are injected by the host; no direct OAuth tokens, network calls or
unsupported claims of access. Unavailable capabilities remain visible blockers.
"""
from datetime import datetime,timezone
ALLOWED={"chat_context","gmail","google_drive","google_calendar"}
def retrieve(case,scope,requests,adapters):
    if scope.get("case")!=case or not all(scope.get(k) is True for k in ("identity_verified","consent_current","channel_safe")):
        raise ValueError("scope invalid")
    results=[];blockers=[]
    for request in requests:
        source=request["source"];selector=request.get("selector")
        if source not in ALLOWED or source not in scope.get("sources",{}) or not selector or selector not in scope["sources"][source]:
            blockers.append({"source":source,"reason":"not_authorized"});continue
        adapter=adapters.get(source)
        if adapter is None:
            blockers.append({"source":source,"reason":"unavailable"});continue
        try:
            records=adapter(selector)
            for r in records:
                if not r.get("reference") or not r.get("observed_at"): raise ValueError("provenance required")
                results.append({"case":case,"source":source,"reference":r["reference"],"observed_at":r["observed_at"],"content":r.get("content"),"confirmed":False})
        except Exception:
            blockers.append({"source":source,"reason":"retrieval_failed"})
    return {"records":results,"blockers":blockers}

def reconcile(records):
    """Group candidate facts without interpreting a survivor's statements as proof."""
    facts={}
    for r in records:
        if not r.get("key") or not r.get("reference") or "value" not in r: raise ValueError("invalid candidate")
        facts.setdefault(r["key"],[]).append(r)
    return {k:{"status":"conflict" if any(x["value"]!=v[0]["value"] for x in v) else "proposed","confirmed":False,"evidence":v} for k,v in facts.items()}
