"""Merge private source exports without treating retrieved facts as confirmed."""
import json
import argparse
from pathlib import Path

def resolve(keys, sources):
    result={}
    for key in sorted(set(keys)):
        candidates=[]
        for source in sources:
            for item in source.get("facts",[]):
                if item.get("key")==key and item.get("value") is not None and item.get("reference"):
                    candidates.append({"value":item["value"],"source":source["source"]+":"+item["reference"]})
        values={json.dumps(c["value"],sort_keys=True) for c in candidates}
        result[key]={"status":"missing" if not values else "proposed" if len(values)==1 else "conflict",
                     "confirmed":False,"candidates":candidates}
        if len(values)==1:
            result[key].update(candidates[0])
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("review")
    p.add_argument("output")
    p.add_argument("sources",nargs="+")
    a=p.parse_args()
    review=json.loads(Path(a.review).read_text())
    keys=[d["key"] for page in review["pages"].values() for d in page["decisions"].values()
          if d.get("status")=="mapped" and d.get("role")=="applicant"]
    sources=[json.loads(Path(s).read_text()) for s in a.sources]
    with open(a.output,"x") as f:
        json.dump(resolve(keys,sources),f,indent=2)
if __name__=="__main__":
    main()
