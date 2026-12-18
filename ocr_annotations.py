"""Export private field annotations to Label Studio and import manual discoveries."""
import hashlib
import json

def export_tasks(data):
    tasks=[]
    for p in data["pages"]:
        x0,y0,x1,y1=p["bounds"]
        w,h=x1-x0,y1-y0
        if p["rotation"] or w<=0 or h<=0:
            raise ValueError("Unsupported page geometry")
        results=[]
        for c in p["candidates"]:
            a,b,d,e=c["rect"]
            results.append({"id":c["id"],"from_name":"field","to_name":"page","type":"rectanglelabels",
                "value":{"x":100*(a-x0)/w,"y":100*(b-y0)/h,"width":100*(d-a)/w,
                         "height":100*(e-b)/h,"rotation":0,"rectanglelabels":["Field"]}})
        tasks.append({"data":{"image":f"/data/local-files/?d=pages/page-{p['page']}.png",
                             "page":p["page"],"sha256":data["sha256"]},
                      "predictions":[{"model_version":"ensemble","result":results}]})
    return tasks

def import_discoveries(data,tasks):
    import copy
    from ocr_inventory import fingerprint
    result=copy.deepcopy(data)
    pages={p["page"]:p for p in result["pages"]}
    for task in tasks:
        if task["data"]["sha256"]!=result["sha256"]:
            raise ValueError("Wrong document")
        p=pages[task["data"]["page"]]
        x0,y0,x1,y1=p["bounds"]
        w,h=x1-x0,y1-y0
        existing={c["id"] for c in p["candidates"]}
        for annotation in task.get("annotations",[]):
            if annotation.get("was_cancelled"):
                continue
            for r in annotation["result"]:
                if r["type"]!="rectanglelabels" or r["id"] in existing:
                    continue
                v=r["value"]
                x,y,a,b=[float(v[k]) for k in ("x","y","width","height")]
                if v.get("rotation",0) or min(x,y)<0 or min(a,b)<=0 or x+a>100 or y+b>100:
                    raise ValueError("Invalid annotation")
                cid="manual-"+hashlib.sha256((str(p["page"])+r["id"]).encode()).hexdigest()[:20]
                if cid not in existing:
                    p["candidates"].append({"id":cid,"kind":"manual_discovery","label":"",
                       "rect":[x0+x*w/100,y0+y*h/100,x0+(x+a)*w/100,y0+(y+b)*h/100]})
                    existing.add(cid)
    result.pop("inventory_sha256",None)
    result["inventory_sha256"]=fingerprint(result)
    return result
