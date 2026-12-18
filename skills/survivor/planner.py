"""Pure, read-only projections of the canonical BPMN and private case observations.

Never sends a message or stores data. Conditions and eligibility are NOT inferred.
Use stdin only for private snapshots and do not run with personal data in CI.
"""
from datetime import date
import argparse
import json
import sys
from pathlib import Path
import importlib.util
_spec = importlib.util.spec_from_file_location("survivor_bpmn_compiler",Path(__file__).with_name("compile.py"))
_compiler = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_compiler)

def enabled(snapshot):
    # A caller must establish these via current consent, identity and channel checks.
    return all(snapshot.get(k) is True for k in ("identity_verified","consent_current","channel_safe"))

def question_plan(model, process, node, snapshot):
    task=model["processes"][process]["nodes"][node]
    # Bootstrap consent questions are permissible without source access.
    if not enabled(snapshot) and task.get("action") != "consent":
        return {"state":"blocked_consent","questions":[],"unknown_conditions":[]}
    facts=snapshot.get("facts",{})
    conditions=snapshot.get("conditions",{})
    pending=[];unknown=[]
    for q in task["questions"]:
        key=q["key"]; when=q["when"]
        applies=True if when=="always" else conditions.get(when)
        if applies is False: continue
        if applies is not True:
            unknown.append({"key":key,"condition":when})
            continue
        f=facts.get(key,{})
        if f.get("confirmed") is True and f.get("fresh") is True and f.get("source") and "value" in f and f["value"] is not None:
            continue
        if q["requirement"]=="optional" and snapshot.get("offer_optional") is not True:
            continue
        pending.append(dict(q,blocking=q["requirement"]!="optional"))
    pending.sort(key=lambda q:not q["blocking"])
    return {"state":"review","questions":pending,"unknown_conditions":unknown}

def daily_plan(model,snapshot):
    if not enabled(snapshot) or (snapshot.get("scheduled") is True and snapshot.get("schedule_opt_in") is not True):
        return {"state":"blocked_consent","tasks":[]}
    today=date.fromisoformat(snapshot["today"])
    tasks=[];seen=set()
    for item in snapshot.get("active",[]):
        instance=item["instance"]
        if instance in seen: raise ValueError("duplicate task instance")
        seen.add(instance)
        p=model["processes"][item["process"]]
        n=p["nodes"][item["node"]]
        status=item["status"]
        if status not in {"ready","waiting","blocked","completed","paused"}: raise ValueError("unknown status")
        if status in {"completed","paused"}: continue
        deadline=date.fromisoformat(item["due"]) if item.get("due") else None
        tasks.append({"instance":instance,"process":item["process"],"node":item["node"],"title":n["title"],"role":n["role"],"status":status,"due":deadline.isoformat() if deadline else None,"overdue":deadline is not None and deadline<today,"approval":n.get("approval"),"help_needed":status=="blocked"})
    tasks.sort(key=lambda t:(t["due"] is None,t["due"] or "",t["status"]!="blocked",t["instance"]))
    return {"state":"private_review","tasks":tasks}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["questions","daily"])
    p.add_argument("process",nargs="?");p.add_argument("node",nargs="?")
    a=p.parse_args();snapshot=json.load(sys.stdin);model=_compiler.compile_model()
    result=question_plan(model,a.process,a.node,snapshot) if a.command=="questions" else daily_plan(model,snapshot)
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    main()
