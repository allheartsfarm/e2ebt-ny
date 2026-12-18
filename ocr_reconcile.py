"""Conservative candidate reconciliation and one-to-one detection benchmarks."""
import math

def rect(value):
    if len(value)!=4:
        raise ValueError("Expected four coordinates")
    x0,y0,x1,y1=map(float,value)
    if not all(map(math.isfinite,(x0,y0,x1,y1))) or x1<=x0 or y1<=y0:
        raise ValueError("Invalid rectangle")
    return [x0,y0,x1,y1]

def iou(a,b):
    a,b=rect(a),rect(b)
    intersection=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return intersection/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection)

def reconcile(detections,threshold=.85):
    """Input must use top-left PDF points and one-based page numbers."""
    groups=[]
    for item in detections:
        item=dict(item,rect=rect(item["rect"]))
        if item["page"]<1:
            raise ValueError("Invalid page")
        matches=[g for g in groups if g["page"]==item["page"] and
                 all(iou(e["rect"],item["rect"])>=threshold for e in g["evidence"])]
        if len(matches)==1:
            matches[0]["evidence"].append(item)
        else:
            groups.append({"page":item["page"],"rect":item["rect"],"evidence":[item]})
    for i,g in enumerate(groups,1):
        g["id"]="ensemble-"+str(i)
        g["review_required"]=True
        g["kind_conflict"]=len({e.get("kind") for e in g["evidence"] if e.get("kind")})>1
    return groups

def benchmark(predictions,truth,threshold=.5):
    edges={i:[j for j,t in enumerate(truth) if p["page"]==t["page"] and iou(p["rect"],t["rect"])>=threshold]
           for i,p in enumerate(predictions)}
    matched={}
    def augment(i,seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in matched or augment(matched[j],seen):
                matched[j]=i
                return True
        return False
    for i in edges:
        augment(i,set())
    tp=len(matched)
    return {"tp":tp,"fp":len(predictions)-tp,"fn":len(truth)-tp,
            "precision":tp/len(predictions) if predictions else None,
            "recall":tp/len(truth) if truth else None,
            "missed_truth_indices":[j for j in range(len(truth)) if j not in matched]}
