"""Compile an E2EBT survivor BPMN reference model into a read-only skill manifest.

No case data is read or written. No emails, filings, schedules or legal decisions
are executed. BPMN is the only authored workflow source.
"""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

B = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
X = "{urn:e2ebt:survivor:1}"
MODEL = Path(__file__).with_name("survivor.bpmn")
KINDS = {"startEvent","endEvent","userTask","manualTask","serviceTask","sendTask",
         "receiveTask","callActivity","exclusiveGateway","eventBasedGateway",
         "intermediateCatchEvent"}

def compile_model(path=MODEL):
    root = ET.parse(path).getroot()
    seen = set()
    for el in root.iter():
        ident = el.get("id")
        if ident:
            if ident in seen:
                raise ValueError("duplicate BPMN id: " + ident)
            seen.add(ident)
    policy = root.find(f"{B}extensionElements/{X}policy")
    if policy is None or policy.get("sourceOfTruth") != "BPMN":
        raise ValueError("missing BPMN policy")
    processes = {}
    owners = {}
    for process in root.findall(B+"process"):
        pid = process.attrib["id"]
        nodes = {}
        for e in process:
            kind = e.tag.removeprefix(B)
            if kind not in KINDS:
                continue
            t = e.find(f"{B}extensionElements/{X}task")
            if t is None:
                raise ValueError("missing task metadata")
            questions = [dict(q.attrib, prompt=q.text or "") for q in t.findall(X+"question")]
            if any(q["requirement"] not in {"required","optional","conditional"} for q in questions):
                raise ValueError("invalid question classification")
            nodes[e.attrib["id"]] = dict(t.attrib, kind=kind, title=e.attrib["name"],
                called=e.get("calledElement"), questions=questions,
                note=e.findtext(B+"documentation") or "",
                duration=e.findtext(f"{B}timerEventDefinition/{B}timeDuration"))
            owners[e.attrib["id"]] = pid
        flows = [dict(f.attrib) for f in process.findall(B+"sequenceFlow")]
        incoming = {k: [] for k in nodes}
        outgoing = {k: [] for k in nodes}
        for f in flows:
            a,z = f["sourceRef"],f["targetRef"]
            if a not in nodes or z not in nodes:
                raise ValueError("cross-process sequence flow")
            incoming[z].append(a)
            outgoing[a].append(z)
        starts = {k for k,v in nodes.items() if v["kind"]=="startEvent"}
        ends = {k for k,v in nodes.items() if v["kind"]=="endEvent"}
        def reachable(seed, edges):
            visited=set(seed); todo=list(seed)
            while todo:
                for k in edges[todo.pop()]:
                    if k not in visited:
                        visited.add(k); todo.append(k)
            return visited
        if reachable(starts,outgoing)!=set(nodes) or reachable(ends,incoming)!=set(nodes):
            raise ValueError("unreachable or nonterminating structure: "+pid)
        for k,v in nodes.items():
            if v["kind"]=="eventBasedGateway" and any(nodes[z]["kind"]!="intermediateCatchEvent" for z in outgoing[k]):
                raise ValueError("event gateway requires catch events")
            if v["kind"]=="exclusiveGateway" and len(outgoing[k])>1 and any(not f.get("name") for f in flows if f["sourceRef"]==k):
                raise ValueError("unlabeled decision: "+k)
        processes[pid]={"title":process.attrib["name"],"nodes":nodes,"flows":flows}
    for p in processes.values():
        for v in p["nodes"].values():
            if v["called"] and v["called"] not in processes:
                raise ValueError("unknown call activity")
    messages=[dict(f.attrib) for f in root.iter(B+"messageFlow")]
    for f in messages:
        if f["sourceRef"] not in owners or f["targetRef"] not in owners or owners[f["sourceRef"]]==owners[f["targetRef"]]:
            raise ValueError("invalid message flow")
    return {"forms":[dict(f.attrib, note=f.text or "") for f in policy.findall(X+"form")],"policy":dict(policy.attrib),"sources":[s.get("url") for s in policy.findall(X+"source")],"processes":processes,"messages":messages}

def questions(manifest, process, node):
    return manifest["processes"][process]["nodes"][node]["questions"]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["compile","show","questions"])
    p.add_argument("process",nargs="?")
    p.add_argument("node",nargs="?")
    a=p.parse_args()
    model=compile_model()
    if a.command=="show":
        model=model["processes"][a.process]
    elif a.command=="questions":
        model=questions(model,a.process,a.node)
    print(json.dumps(model,indent=2))
if __name__=="__main__":
    main()
