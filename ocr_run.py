"""Run the BPMN-defined OCR workflow with explicit private review inputs."""
import argparse
import json
from pathlib import Path
from ocr_workflow import compile_model, advance
from ocr_pipeline import extract, audit
from ocr_inventory import load_inventory
from ocr_draft import plan, render

def run(pdf, cache, review=None, answers=None, output=None, evidence=None):
    model=compile_model(Path(__file__).with_name("ocr-pipeline.bpmn"))
    node=model["start"]
    trace=[]
    data=None
    report=None
    edits=None
    pending=None
    while node is not None:
        trace.append(node)
        flow=None
        if node=="extract":
            data=extract(pdf,cache) if evidence is None else load_inventory(pdf,cache,evidence)
        elif node=="review":
            if review is None:
                return {"state":node,"trace":trace,"sha256":data["sha256"]}
        elif node=="audit":
            report=audit(data,review)
        elif node=="gate":
            if not report["ready_for_answer_review"]:
                return {"state":advance(model,node),"trace":trace,"audit":report}
            flow="pass"
        elif node=="answers":
            if answers is None or output is None:
                return {"state":node,"trace":trace,"audit":report}
            from ocr_choices import validate_groups
            conflicts=validate_groups(data,review,answers)
            if conflicts:
                return {"state":node,"trace":trace,"errors":conflicts}
            edits,pending=plan(data,review,answers)
        elif node=="draft":
            render(pdf,data,edits,output)
        elif node=="visual":
            from ocr_pipeline import digest
            return {"state":node,"trace":trace,"draft":True,"source_sha256":digest(pdf),"draft_sha256":digest(output),
                    "applied":len(edits),"pending":pending,
                    "visual_review_required":True}
        elif node not in ("start","end"):
            raise ValueError("No service binding for "+node)
        node=advance(model,node,flow)
    raise ValueError("Unexpected workflow termination")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("pdf")
    p.add_argument("--cache",required=True)
    p.add_argument("--review")
    p.add_argument("--answers")
    p.add_argument("--output")
    p.add_argument("--evidence")
    a=p.parse_args()
    def load(path):
        return json.loads(Path(path).read_text()) if path else None
    print(json.dumps(run(a.pdf,a.cache,load(a.review),load(a.answers),a.output,load(a.evidence)),indent=2))

if __name__=="__main__":
    main()
