"""Private field-level manual review records; never writes applicant answers."""
def unresolved(report, records):
    pending=report["pending"]
    if len(set(pending))!=len(pending):
        raise ValueError("Duplicate pending field IDs")
    seen=set()
    for r in records:
        field=r.get("field_id")
        if field not in pending or field in seen:
            raise ValueError("Unknown or duplicate field")
        if r.get("source_sha256")!=report["source_sha256"] or r.get("draft_sha256")!=report["draft_sha256"]:
            raise ValueError("Stale manual review")
        if r.get("status")!="not_applicable" or not all(isinstance(r.get(k),str) and r[k].strip() for k in ("reviewer","reason","evidence")):
            raise ValueError("Only documented inapplicability may resolve an unchanged draft")
        seen.add(field)
    return [field for field in pending if field not in seen]
