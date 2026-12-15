"""Generate review-only field maps from native PDF controls, printed labels or local OCR."""
import csv
import io
import re
import subprocess
from collections import defaultdict
import fitz

LABELS = {
    "name": r"(?:client\s*/\s*patient|applicant(?:'s)?|member|participant|full|client|patient)\s+name|name of disabled person",
    "first": r"first name", "last": r"last name",
    "case": r"(?:case|applicant)\s*(?:number|no\.?|#)",
    "dob": r"date of birth|d\.?o\.?b\.?",
    "mailing": r"(?:applicant mailing|mailing) address",
    "phone": r"(?:daytime|applicant|cell|home) (?:telephone|phone)(?: number)?",
    "email": r"(?:applicant )?e-?mail(?: address)?",
    "cin": r"cin",
}
PROTECTED = re.compile(r"provider|clinician|worker|professional|doctor|physician|emergency contact|representative|referrer|referring|signature|attest|authorize|guardian|witness|certif|consent|diagnos|office use|social security|\bssn\b", re.I)
SOURCES = {
    "SSA-3373-BK": "https://www.ssa.gov/forms/ssa-3373-bk.pdf",
    "FIA-1021w": "https://www.nyc.gov/assets/hra/downloads/pdf/ABAWD-Medical-Statement-FIA-1021w.pdf",
    "LDSS-4942": "https://www.nyc.gov/assets/hra/ACCESSNYC/pdf/SNAPFAQ/english/LDSS-4942-7.pdf",
}


def identify(text):
    normalized = re.sub(r"[^a-z0-9]", "", text.lower())
    for form in SOURCES:
        if form.lower().replace("-", "") in normalized:
            return form
    if "phoenixhouse" in normalized and "clubhouse" in normalized:
        return "Phoenix-House"
    if "authorization" in normalized and ("hra" in normalized or "humanresourcesadministration" in normalized):
        return "HRA-authorization-unverified"
    return "unclassified"


def words(page):
    native = page.get_text("words")
    if sum(len(w[4].strip("_")) for w in native) >= 10:
        return native, "text"
    pix = page.get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY)
    result = subprocess.run(["tesseract","stdin","stdout","--psm","6","tsv"],
                            input=pix.tobytes("png"), capture_output=True, check=True, timeout=60)
    rows = csv.DictReader(io.StringIO(result.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE)
    output = []
    for row in rows:
        if row["level"] != "5" or float(row["conf"]) < 55:
            continue
        x, y, w, h = [int(row[k])/3 for k in ("left","top","width","height")]
        output.append((x,y,x+w,y+h,row["text"],row["block_num"],row["par_num"],row["line_num"]))
    return output, "ocr"


def classify(label):
    label = re.sub(r"([a-z])([A-Z])", r"\1 \2", label).replace("_"," ").strip(" :")
    if PROTECTED.search(label):
        return None
    return next((k for k, pattern in LABELS.items() if re.fullmatch(pattern, label, re.I)), None)


def physical_fields(page, tokens, form):
    lines = defaultdict(list)
    for token in tokens:
        lines[tuple(token[5:8]) if len(token)==8 and isinstance(token[5],str) else tuple(token[5:7])].append(token)
    for line in lines.values():
        line.sort(key=lambda w:w[0])
        for i, first in enumerate(line):
            for n in (4,3,2,1):
                group = line[i:i+n]
                if len(group)!=n:
                    continue
                label = " ".join(w[4] for w in group).rstrip("_")
                key = classify(label)
                if form == "FIA-1021w" and page.number==0 and label.lower().strip(":")=="address":
                    key = "mailing"
                if not key or PROTECTED.search(" ".join(w[4] for w in line[:i])):
                    continue
                end = group[-1]
                x, y = end[2]+3, end[3]
                next_word = line[i+n] if i+n < len(line) else None
                right = min(page.rect.width-28, x+230)
                if next_word:
                    if re.fullmatch(r"[_—.\-]+",next_word[4]):
                        right = min(right, next_word[2])
                    else:
                        right = min(right, next_word[0]-3)
                rect = fitz.Rect(x,y-14,right,y)
                if form=="SSA-3373-BK" and key=="name":
                    rect = fitz.Rect(first[0],y+1,min(first[0]+290,page.rect.width*.55),y+17)
                if rect.width >= 32 and page.rect.contains(rect):
                    yield {"key":key,"rect":[round(v,2) for v in rect]}
                break


def discover(path, sha):
    fields, warnings, sources = [], [], []
    with fitz.open(path) as doc:
        if doc.needs_pass or not doc.is_pdf:
            raise ValueError("Locked or invalid PDF")
        form = "unclassified"
        for page in doc:
            if page.rotation:
                warnings.append(f"Page {page.number+1} requires rotation review")
                continue
            try:
                tokens, method = words(page)
            except (OSError, subprocess.SubprocessError):
                tokens, method = [], "OCR unavailable"
                warnings.append(f"Page {page.number+1} needs manual inspection")
            sources.append(method)
            if form=="unclassified":
                form = identify(" ".join(w[4] for w in tokens))
            widgets = list(page.widgets())
            if any(w.field_value and w.field_value!="Off" for w in widgets):
                raise ValueError("Existing answers or signature require separate review")
            if form=="FIA-1021w" and page.number!=0:
                continue
            if form=="SSA-3373-BK" and page.number!=2:
                continue
            candidates = []
            for w in widgets:
                label = w.field_label or w.field_name or ""
                if w.field_type!=7 or w.field_flags&1 or PROTECTED.search(w.field_name or ""):
                    continue
                key = classify(label) or classify(w.field_name or "")
                if key and not PROTECTED.search(label):
                    candidates.append({"key":key,"widget":w.field_name})
            printed = list(physical_fields(page, tokens, form))
            if not widgets:
                candidates = printed
            else:
                for field in printed:
                    rect = fitz.Rect(field["rect"])
                    nearby = [w for w in widgets if w.field_type==7 and not w.field_flags&1
                              and not PROTECTED.search((w.field_name or "")+" "+(w.field_label or ""))
                              and rect.intersects(w.rect)]
                    if len(nearby)==1 and not any(c["widget"]==nearby[0].field_name for c in candidates):
                        candidates.append({"key":field["key"],"widget":nearby[0].field_name})
            if widgets and not candidates:
                warnings.append(f"Page {page.number+1} has unmapped controls")
            for candidate in candidates:
                fields.append({"page":page.number+1,"kind":"text","owner":"applicant",**candidate})
    return {"id":form+"-"+sha[:10],"file":path.name,"sha":sha,"reviewedBlank":False,
            "fields":fields,"questions":{f["key"]:"Confirm "+f["key"]+" for this form?" for f in fields},
            "review":"Check edition, blank status, field ownership and placement before approval.",
            "methods":sources,"warnings":warnings,"reference":SOURCES.get(form)}


def preview(path, spec, target):
    with fitz.open(path) as doc:
        for field in spec["fields"]:
            page = doc[field["page"]-1]
            rect = (fitz.Rect(field["rect"]) if "rect" in field else
                    next(w.rect for w in page.widgets() if w.field_name==field["widget"]))
            page.draw_rect(rect,color=(.85,.21,.05),width=1)
            page.insert_text((rect.x0+1,rect.y1-2),field["key"],fontsize=8,color=(.7,.1,0))
        doc.save(target)
