"""Generate private annotated review PDF and an editable decision template."""
import argparse
from ocr_semantics import hints, choice_groups
import json
from pathlib import Path
from ocr_pipeline import digest
from ocr_inventory import load_inventory
import flatform as flat

def review_template(data):
    return {"sha256":data["sha256"],"inventory_sha256":data.get("inventory_sha256"),"pages":{
        str(p["page"]):{"visual_review":False,"reviewer":"","unresolved_regions":None,
        "choice_group_suggestions":choice_groups(p),"choice_groups":[],"choice_groups_reviewed":False,
        "table_evidence":p.get("table_evidence",{}),
        "decisions":{c["id"]:{"status":"unresolved","reason":"","key":"",
            "role":"","answer_type":"","label":c["label"],"rect":c["rect"],"semantic_hints":hints(c)}
            for c in p["candidates"]}} for p in data["pages"]}}

def preview(pdf,data,output):
    if digest(pdf)!=data["sha256"]:
        raise ValueError("Fingerprint mismatch")
    with flat.fitz.open(pdf) as doc:
        for p in data["pages"]:
            page=doc[p["page"]-1]
            if page.rotation:
                raise ValueError("Rotated page needs manual review")
            for c in p["candidates"]:
                r=flat.fitz.Rect(c["rect"])
                color=(0,.45,.8) if c["kind"]=="widget" else (.8,.3,0)
                page.draw_rect(r,color=color,width=.7)
                page.insert_text((r.x0,r.y0+6),c["id"],fontsize=5,color=color)
        doc.save(output)

def main():
    p=argparse.ArgumentParser()
    for name in ("pdf","cache","review","preview"):
        p.add_argument(name)
    p.add_argument("--evidence")
    a=p.parse_args()
    if Path(a.review).exists() or Path(a.preview).exists():
        raise ValueError("Review outputs must not already exist")
    data=load_inventory(a.pdf,a.cache,json.loads(Path(a.evidence).read_text()) if a.evidence else None)
    preview(a.pdf,data,a.preview)
    with open(a.review,"x") as f:
        json.dump(review_template(data),f,indent=2)
if __name__=="__main__":
    main()
