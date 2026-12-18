"""Generate review-only semantic hints; never infer applicant answers."""
import re

RULES=[
 ("applicant.first_name",r"\bfirst name\b"),
 ("applicant.last_name",r"\b(last name|surname)\b"),
 ("applicant.date_of_birth",r"\b(date of birth|dob)\b"),
 ("applicant.email",r"\be-?mail\b"),
 ("applicant.phone",r"\b(phone|telephone)\b"),
 ("applicant.address",r"\b(street address|mailing address|home address)\b"),
 ("applicant.zip",r"\b(zip|postal code)\b"),
]
PROTECTED=re.compile(r"signature|initials?|attest|consent|witness|notary|office use|provider|clinician|physician|social security|\bssn\b",re.I)

def hints(candidate):
    label=" ".join(str(candidate.get(k,"")) for k in ("label","question"))
    if PROTECTED.search(label):
        return {"protected":True,"suggestions":[]}
    keys=[key for key,pattern in RULES if re.search(pattern,label,re.I)]
    return {"protected":False,"suggestions":keys,"ambiguous":len(keys)!=1}

def choice_groups(page):
    """Propose nearby horizontal or vertical choice groups for human review."""
    choices=[c for c in page["candidates"] if any(t in str(c.get("kind","")).lower()+" "+str(c.get("widget_type","")).lower() for t in ("choice","check","radio"))]
    groups=[]
    for a in choices:
        x,y,u,v=a["rect"]
        peers=[]
        for b in choices:
            if a is b: continue
            l,t,r,s=b["rect"]
            horizontal=abs((y+v-t-s)/2)<=6 and abs((x+u-l-r)/2)<=144
            vertical=abs((x+u-l-r)/2)<=6 and abs((y+v-t-s)/2)<=36
            if horizontal or vertical: peers.append(b["id"])
        if peers:
            group=sorted([a["id"]]+peers)
            if group not in groups: groups.append(group)
    return [{"candidates":g,"status":"unresolved","exclusive":None} for g in groups]
