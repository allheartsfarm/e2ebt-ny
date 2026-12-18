"""Bind final human review to the exact draft and source fingerprints."""
from ocr_pipeline import digest

def final_gate(source,draft,pending,approval):
    errors=[]
    if approval.get("source_sha256")!=digest(source):
        errors.append("Source fingerprint mismatch")
    if approval.get("draft_sha256")!=digest(draft):
        errors.append("Draft fingerprint mismatch")
    if approval.get("visual_review") is not True or not approval.get("reviewer"):
        errors.append("Explicit visual approval required")
    if pending:
        errors.append("Unresolved manual or missing fields")
    return {"complete":not errors,"errors":errors}

def resume(source,draft,report,approval):
    from ocr_workflow import compile_model,advance
    from pathlib import Path
    if report.get("state")!="visual" or report.get("draft") is not True or not isinstance(report.get("pending"),list):
        raise ValueError("Expected visual-stage workflow report")
    if report.get("draft_sha256")!=digest(draft) or report.get("source_sha256")!=digest(source):
        raise ValueError("Workflow report fingerprint mismatch")
    from ocr_manual import unresolved
    pending=unresolved(report,approval.get("manual_records",[]))
    result=final_gate(source,draft,pending,approval)
    model=compile_model(Path(__file__).with_name("ocr-pipeline.bpmn"))
    state=advance(model,"visual") if result["complete"] else "visual"
    return dict(result,state=state)

def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser()
    for name in ("source","draft","workflow_report","approval"):
        p.add_argument(name)
    a=p.parse_args()
    report=json.loads(Path(a.workflow_report).read_text())
    approval=json.loads(Path(a.approval).read_text())
    result=resume(a.source,a.draft,report,approval)
    print(json.dumps(result))
    return 0 if result["complete"] else 1

if __name__=="__main__":
    raise SystemExit(main())
