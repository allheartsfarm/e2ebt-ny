"""Compile the restricted OCR BPMN graph into a deterministic workflow."""
import xml.etree.ElementTree as ET
from pathlib import Path
import json

NS="{http://www.omg.org/spec/BPMN/20100524/MODEL}"
SUPPORTED={"startEvent","endEvent","serviceTask","userTask","exclusiveGateway"}

def compile_model(path):
    root=ET.parse(path).getroot()
    process=root.find(NS+"process")
    nodes,edges={},{}
    for e in process:
        kind=e.tag.removeprefix(NS)
        if kind in SUPPORTED:
            nodes[e.attrib["id"]]={"kind":kind,"name":e.get("name",""),"default":e.get("default")}
        elif kind=="sequenceFlow":
            edges[e.attrib["id"]]=(e.attrib["sourceRef"],e.attrib["targetRef"])
        else:
            raise ValueError("Unsupported BPMN element: "+kind)
    starts=[k for k,v in nodes.items() if v["kind"]=="startEvent"]
    if len(starts)!=1:
        raise ValueError("Expected one start")
    outgoing={k:{} for k in nodes}
    for k,(a,b) in edges.items():
        if a not in nodes or b not in nodes:
            raise ValueError("Unknown flow endpoint")
        outgoing[a][k]=b
    for k,v in nodes.items():
        n=len(outgoing[k])
        if v["kind"]=="endEvent" and n!=0:
            raise ValueError("End must terminate")
        if v["kind"]=="exclusiveGateway":
            if n<2 or v["default"] not in outgoing[k]:
                raise ValueError("Invalid gateway")
        elif v["kind"]!="endEvent" and n!=1:
            raise ValueError("Expected one outgoing flow")
    return {"start":starts[0],"nodes":nodes,"outgoing":outgoing}

def advance(model,node,flow=None):
    edges=model["outgoing"][node]
    kind=model["nodes"][node]["kind"]
    if kind=="endEvent":
        return None
    if kind=="exclusiveGateway":
        if flow is None:
            flow=model["nodes"][node]["default"]
        if flow not in edges:
            raise ValueError("Unknown gateway flow")
        return edges[flow]
    if flow is not None:
        raise ValueError("Unexpected branch selection")
    return next(iter(edges.values()))

if __name__=="__main__":
    print(json.dumps(compile_model(Path(__file__).with_name("ocr-pipeline.bpmn")),indent=2,sort_keys=True))
