"""Private, content-addressed extraction and explicit field coverage review."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import flatform as flat
import ocr_printed

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def extract(pdf, cache):
    import fcntl
    cache=Path(cache)
    cache.mkdir(mode=0o700,parents=True,exist_ok=True)
    sha=digest(pdf)
    fd=os.open(cache/(sha+".v3.lock"),os.O_CREAT|os.O_RDWR,0o600)
    with os.fdopen(fd,"r+") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if digest(pdf)!=sha:
            raise ValueError("PDF changed before extraction")
        return _extract_locked(pdf,cache)

def _extract_locked(pdf, cache):
    sha = digest(pdf)
    cache = Path(cache)
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = cache / (sha + ".v3.json")
    if target.exists():
        data = json.loads(target.read_text())
        if data["sha256"] != sha or data["version"] != 3:
            raise ValueError("Invalid cache")
        return data
    pages = []
    with flat.fitz.open(pdf) as doc:
        for page in doc:
            native = page.get_text("words")
            native_ok = flat.readable(native)
            words = [tuple(w[:7])+(0,) for w in native] if native_ok else flat.ocr_words(page)
            method = "native" if native_ok else "ocr"
            lines = flat.merge_continuations(flat.lines_of(words))
            boxes, rules, verticals = flat.vector_shapes(page)
            if not boxes and not rules:
                boxes, rules, verticals = flat.raster_shapes(page)
            candidates = []
            def add(kind, rect, label, **extra):
                candidates.append(dict(id=f"p{page.number+1}-{len(candidates)+1}",
                    kind=kind, rect=list(rect), label=label, **extra))
            for w in page.widgets() or []:
                add("widget", w.rect, w.field_label or w.field_name or "",
                    widget=w.field_name, widget_type=w.field_type_string,
                    choice_values=w.choice_values if w.field_type_string in ("ComboBox","ListBox") else None)
            for s in flat.spaces(page, words, lines, boxes, rules, verticals):
                add(s["kind"], s["rect"], s["label"],
                    question=flat.question_of(s, lines))
            # Native text placeholders are invisible to vector-only discovery.
            # Keep them alongside existing candidates; overlaps need review.
            if native_ok:
                for s in ocr_printed.detect(page,native):
                    add(s["kind"],s["rect"],s["label"],printed_token=s["printed_token"],token_rect=s["token_rect"],
                        question=flat.question_of({"rect":flat.fitz.Rect(s["rect"])},lines))
            pages.append(dict(page=page.number+1, rotation=page.rotation,
                bounds=list(page.rect), method=method, words=words,
                geometry=dict(boxes=list(map(list,boxes)), rules=list(map(list,rules)),
                              verticals=list(map(list,verticals))), candidates=candidates,
                table_evidence=ocr_printed.tables(page) if native_ok else {"tables":[],"error":"not_native"}))
    data = dict(version=3, sha256=sha, pages=pages)
    if digest(pdf) != sha:
        raise ValueError("PDF changed during extraction")
    with tempfile.NamedTemporaryFile(mode="w", dir=cache, delete=False) as f:
        json.dump(data,f,ensure_ascii=False)
        temp=f.name
    os.replace(temp,target)
    return json.loads(target.read_text())

def audit(extraction, review):
    errors=[]
    if review.get("sha256") != extraction["sha256"]:
        errors.append("Document fingerprint mismatch")
    if extraction.get("inventory_sha256") != review.get("inventory_sha256"):
        errors.append("Inventory fingerprint mismatch")
    reviewed=review.get("pages",{})
    for page in extraction["pages"]:
        n=str(page["page"])
        record=reviewed.get(n,{})
        if record.get("visual_review") is not True:
            errors.append(f"Page {n}: visual review required")
        if not record.get("reviewer"):
            errors.append(f"Page {n}: reviewer required")
        decisions=record.get("decisions",{})
        ids={c["id"] for c in page["candidates"]}
        for cid in sorted(ids):
            d=decisions.get(cid,{})
            if d.get("status") not in ("mapped","manual","not_field","duplicate"):
                errors.append(f"{cid}: unresolved")
            elif not d.get("reason"):
                errors.append(f"{cid}: missing rationale")
            elif d["status"]=="mapped" and not all(d.get(k) for k in ("key","role","answer_type")):
                errors.append(f"{cid}: incomplete semantic mapping")
        for cid in sorted(set(decisions)-ids):
            errors.append(f"{cid}: unknown candidate")
        if record.get("unresolved_regions",None)!=[]:
            errors.append(f"Page {n}: unresolved regions not cleared")
    from ocr_choices import validate_groups
    errors.extend(validate_groups(extraction,review))
    from ocr_dependencies import validate_dependencies
    errors.extend(validate_dependencies(review))
    return {"ready_for_answer_review":not errors,"errors":errors}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("pdf")
    p.add_argument("--cache",required=True)
    p.add_argument("--review")
    args=p.parse_args()
    data=extract(args.pdf,args.cache)
    if args.review:
        report=audit(data,json.loads(Path(args.review).read_text()))
        print(json.dumps(report,indent=2))
        return 0 if report["ready_for_answer_review"] else 1
    print(json.dumps({"sha256":data["sha256"],"pages":len(data["pages"]),
        "candidates":sum(len(p["candidates"]) for p in data["pages"])}))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
