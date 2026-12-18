"""Restricted BPMN interpreter. External actors are observed, never impersonated.

All transitions are derived from the canonical model. A trusted host must
validate actual identity, permissions, sender provenance and approval; this
module is not itself an authentication or legal eligibility engine.
"""
from datetime import datetime, timezone, timedelta
import hashlib
import json
import importlib.util
from pathlib import Path

_spec=importlib.util.spec_from_file_location("survivor_model",Path(__file__).with_name("compile.py"))
C=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(C)
def fingerprint(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def utc(s):
    d=datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None: raise ValueError("timezone required")
    return d.astimezone(timezone.utc)

def start(model, process, case, instance, node=None):
    if process not in {"journey","evidence","msp_intake","protection","compensation","referrals","monitor"}:
        raise ValueError("external processes may not be executed")
    p=model["processes"][process]
    starts=[k for k,v in p["nodes"].items() if v["kind"]=="startEvent"]
    node=node or (starts[0] if len(starts)==1 else None)
    if node not in starts or not case or not instance: raise ValueError("explicit start and scope required")
    return {"case":case,"instance":instance,"process":process,"node":node,"revision":0,"model":fingerprint(model),"history":[],"stack":[],"seen":[],"finished":False}

def advance(model,state,event,scope):
    if state["finished"] or state["model"]!=fingerprint(model): raise ValueError("finished or changed model")
    if any(scope.get(k) is not True for k in ("identity_verified","consent_current","channel_safe")) or scope.get("case")!=state["case"]:
        raise ValueError("case scope or consent invalid")
    for k in ("case","instance","revision"):
        if event.get(k)!=state[k]: raise ValueError("stale or unrelated event")
    eid=event.get("id")
    if not eid or eid in state["seen"]: raise ValueError("duplicate or missing event id")
    now=utc(event["at"])
    if state["history"] and now<utc(state["history"][-1]["at"]): raise ValueError("event out of order")
    p=model["processes"][state["process"]];n=p["nodes"][state["node"]]
    outgoing=[f for f in p["flows"] if f["sourceRef"]==state["node"]]
    kind=n["kind"]
    if state["node"]=="mo_daily_start" and scope.get("schedule_opt_in") is not True: raise ValueError("schedule not approved")
    if kind=="exclusiveGateway":
        if event.get("kind")!="decision" or event.get("verified") is not True or not event.get("source"):
            raise ValueError("explicit observed decision required")
        outgoing=[f for f in outgoing if f["id"]==event.get("flow")]
    elif kind=="eventBasedGateway":
        outgoing=[f for f in outgoing if f["id"]==event.get("flow")]
        if event.get("kind")!="select_wait": raise ValueError("wait selection required")
    elif kind=="intermediateCatchEvent":
        if n.get("duration"):
            if event.get("kind")!="timer" or not state.get("entered_at") or now<utc(state["entered_at"])+timedelta(days=1) or n["duration"]!="P1D":
                raise ValueError("timer not due")
        else:
            if event.get("kind")!="message" or event.get("verified") is not True or not event.get("source"):
                raise ValueError("verified message required")
            allowed=scope.get("message_sources",{}).get(state["node"],[])
            if event.get("source") not in allowed: raise ValueError("uncorrelated source")
    elif kind=="callActivity":
        if event.get("kind")!="enter_call": raise ValueError("explicit call entry required")
        target=n["called"]
        starts=[k for k,v in model["processes"][target]["nodes"].items() if v["kind"]=="startEvent"]
        target_start=event.get("start") or (starts[0] if len(starts)==1 else None)
        if target_start not in starts or len(outgoing)!=1: raise ValueError("invalid call")
        out=json.loads(json.dumps(state));out["stack"].append({"process":state["process"],"return":outgoing[0]["targetRef"]})
        out.update(process=target,node=target_start)
        return record(out,event)
    elif kind=="endEvent":
        if event.get("kind")!="complete": raise ValueError("completion required")
        out=json.loads(json.dumps(state))
        if out["stack"]:
            frame=out["stack"].pop();out.update(process=frame["process"],node=frame["return"])
        else: out["finished"]=True
        return record(out,event)
    else:
        if event.get("kind")!="complete": raise ValueError("completion required")
        if kind in {"userTask","manualTask"} and event.get("actor")!=n["role"]:
            raise ValueError("wrong role")
        if n.get("approval") or kind=="sendTask":
            proof=event.get("approval",{})
            if not event.get("payload") or proof.get("case")!=state["case"] or proof.get("node")!=state["node"] or proof.get("revision")!=state["revision"] or proof.get("payload_hash")!=fingerprint(event["payload"]) or proof.get("confirmed") is not True:
                raise ValueError("exact current action approval required")
        if kind=="sendTask" and (event.get("verified") is not True or not event.get("receipt")):
            raise ValueError("verified external action receipt required")
    if len(outgoing)!=1: raise ValueError("transition must resolve exactly one flow")
    out=json.loads(json.dumps(state));out["node"]=outgoing[0]["targetRef"]
    return record(out,event)

def record(out,event):
    out["seen"].append(event["id"]);out["revision"]+=1;out["entered_at"]=event["at"]
    out["history"].append({"id":event["id"],"at":event["at"],"kind":event["kind"],"event_hash":fingerprint(event)})
    return out
