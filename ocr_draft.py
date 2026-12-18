"""Review-gated draft generation. All inputs and outputs are private."""
import json
import argparse
from pathlib import Path
import tempfile
import os
from ocr_pipeline import extract, audit, digest
from ocr_choices import validate_groups
import flatform as flat
import ocr_printed
import re

PROTECTED = re.compile(r"signature|initials?|attest|consent|witness|notary|office use|provider|clinician|physician|social security|\bssn\b", re.I)

def plan(data, review, answers):
    gate = audit(data, review)
    if not gate["ready_for_answer_review"]:
        raise ValueError("; ".join(gate["errors"]))
    conflicts=validate_groups(data,review,answers)
    if conflicts:
        raise ValueError("; ".join(conflicts))
    edits, pending = [], []
    for page in data["pages"]:
        decisions = review["pages"][str(page["page"])]["decisions"]
        for c in page["candidates"]:
            d = decisions[c["id"]]
            if d["status"] != "mapped":
                if d["status"] == "manual":
                    pending.append(c["id"])
                continue
            key = d["key"]
            if d["role"] != "applicant" or PROTECTED.search(c["label"]+" "+key):
                pending.append(c["id"])
                continue
            condition = d.get("condition")
            if condition:
                dep = answers.get(condition["key"], {})
                if dep.get("confirmed") is not True or "value" not in dep:
                    pending.append(c["id"])
                    continue
                if dep["value"] != condition["equals"]:
                    continue
            a = answers.get(key,{})
            if a.get("confirmed") is not True or not a.get("source") or "value" not in a or a["value"] is None:
                pending.append(c["id"])
                continue
            value = a["value"]
            if d["answer_type"] == "boolean":
                if type(value) is not bool:
                    raise ValueError("Boolean required: "+key)
            elif d["answer_type"] == "text":
                if not isinstance(value,str) or not value.strip():
                    raise ValueError("Nonempty text required: "+key)
            else:
                raise ValueError("Unsupported answer type: "+key)
            edits.append(dict(c,page=page["page"],value=value,answer_type=d["answer_type"]))
    return edits,pending

def widget_matches(w,e):
    if e["answer_type"]=="boolean" and w.field_type_string=="CheckBox":
        return (w.field_value not in ("Off",False,None,"")) == e["value"]
    return w.field_value==e["value"]

def render(pdf, data, edits, output):
    if digest(pdf)!=data["sha256"]:
        raise ValueError("PDF fingerprint mismatch")
    output=Path(output)
    if output.resolve()==Path(pdf).resolve() or output.exists():
        raise ValueError("Output must be a new file")
    fd,tmp=tempfile.mkstemp(suffix=".pdf",dir=output.parent)
    os.close(fd)
    try:
        with flat.fitz.open(pdf) as doc:
            for e in edits:
                page=doc[e["page"]-1]
                if page.rotation:
                    raise ValueError("Rotated page requires manual handling")
                rect=flat.fitz.Rect(e["rect"])
                if rect.is_empty or not page.rect.contains(rect):
                    raise ValueError("Invalid field bounds")
                if e["kind"] in ("printed_check","printed_line","printed_mask"):
                    ocr_printed.write(page,e)
                elif e["kind"]=="widget":
                    matches=[w for w in page.widgets() or [] if w.field_name==e["widget"] and w.rect==rect]
                    if len(matches)!=1:
                        raise ValueError("Ambiguous widget")
                    w=matches[0]
                    if w.field_flags&1:
                        raise ValueError("Read-only widget")
                    if w.field_type_string=="Text" and e["answer_type"]=="text" and not w.field_value:
                        w.field_value=e["value"]
                        w.update()
                    elif w.field_type_string in ("ComboBox","ListBox") and e["answer_type"]=="text":
                        if w.field_value or w.field_flags & (1<<21):
                            raise ValueError("Populated or multiselect choice widget")
                        if e["value"] not in (w.choice_values or []):
                            raise ValueError("Value is not a declared PDF choice")
                        w.field_value=e["value"]
                        w.update()
                    elif w.field_type_string=="CheckBox" and e["answer_type"]=="boolean":
                        if w.field_value not in ("Off",False,None,""):
                            raise ValueError("Existing checkbox selection")
                        if e["value"]:
                            state=w.on_state()
                            if not state or state=="Off":
                                raise ValueError("Unknown checkbox export state")
                            w.field_value=state
                            w.update()
                    else:
                        raise ValueError("Populated or unsupported widget")
                else:
                    if e["answer_type"]=="boolean":
                        if e["kind"]!="check":
                            raise ValueError("Boolean requires checkbox")
                        if not e["value"]:
                            continue
                        value="X"
                    else:
                        if e["kind"]!="text":
                            raise ValueError("Text requires writing area")
                        value=e["value"]
                    if page.get_textbox(rect).strip():
                        raise ValueError("Existing text in field")
                    if not flat.write_box(page,rect,value):
                        raise ValueError("Text does not fit")
            doc.save(tmp)
        with flat.fitz.open(tmp) as result, flat.fitz.open(pdf) as original:
            if len(result)!=len(original):
                raise ValueError("Page count changed")
            for e in edits:
                page=result[e["page"]-1]
                if e["kind"] in ("printed_check","printed_line","printed_mask"):
                    if not ocr_printed.verify(original[e["page"]-1],page,e):
                        raise ValueError("Printed field verification failed")
                elif e["kind"]=="widget":
                    if not any(w.field_name==e["widget"] and w.rect==flat.fitz.Rect(e["rect"]) and widget_matches(w,e) for w in page.widgets() or []):
                        raise ValueError("Widget verification failed")
                elif e["value"] is not False:
                    expected="X" if e["value"] is True else e["value"]
                    if " ".join(expected.split()) not in " ".join(page.get_textbox(flat.fitz.Rect(e["rect"])).split()):
                        raise ValueError("Text verification failed")
        from ocr_pixels import verify_pixels
        if not verify_pixels(pdf,tmp,edits)["passed"]:
            raise ValueError("Unexpected visual changes outside approved regions")
        os.link(tmp,output)
    finally:
        os.unlink(tmp)

def main():
    p=argparse.ArgumentParser()
    for arg in ("pdf","cache","review","answers","output"):
        p.add_argument(arg)
    a=p.parse_args()
    data=extract(a.pdf,a.cache)
    review=json.loads(Path(a.review).read_text())
    answers=json.loads(Path(a.answers).read_text())
    edits,pending=plan(data,review,answers)
    render(a.pdf,data,edits,a.output)
    print(json.dumps({"draft":True,"applied":len(edits),"pending":pending,"visual_review_required":True}))
if __name__=="__main__":
    main()
