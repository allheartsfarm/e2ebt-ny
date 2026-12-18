"""Merge external field evidence into the authoritative review inventory."""
import copy
import hashlib
import json
from ocr_reconcile import iou, rect

def fingerprint(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def merge(bundle):
    data=copy.deepcopy(bundle["baseline"])
    if bundle["sha256"]!=data["sha256"]:
        raise ValueError("Evidence fingerprint mismatch")
    pages={p["page"]:p for p in data["pages"]}
    for engine,items in sorted(bundle["evidence"].items()):
        if engine not in ("FFDNet-L","FFDNet-S","opencv"):
            continue
        for item in items:
            p=pages[item["page"]]
            if p["rotation"]:
                raise ValueError("Rotated external evidence requires normalization")
            r=rect(item["rect"])
            bounds=p["bounds"]
            if r[0]<bounds[0] or r[1]<bounds[1] or r[2]>bounds[2] or r[3]>bounds[3]:
                raise ValueError("External field outside page")
            matches=[c for c in p["candidates"] if iou(c["rect"],r)>=.85]
            if len(matches)==1:
                matches[0].setdefault("external_evidence",[]).append(item)
            else:
                p["candidates"].append({"id":f'p{p["page"]}-external-{len(p["candidates"])+1}',
                    "kind":"external","rect":r,"label":item.get("label",""),
                    "external_evidence":[item]})
    data["inventory_sha256"]=fingerprint(data)
    return data

def load_inventory(pdf,cache,evidence=None):
    from ocr_pipeline import extract,digest
    if evidence is None:
        return extract(pdf,cache)
    if evidence["sha256"]!=digest(pdf):
        raise ValueError("Evidence does not match original PDF")
    return merge(evidence)
