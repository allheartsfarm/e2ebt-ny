"""Private document drafts from confirmed case answers. Evidence stays in separate files."""
from html import escape
from io import BytesIO
import hashlib
import json
import uuid
import fitz
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

DOCUMENTS = {
    "housing": ("Housing declaration", [
        ("name","Full name"),("declaration_date","Date of statement"),
        ("housing_statement","Current living situation in your own words"),
        ("mailing","Mailing address, if applicable"),("case","Case number")]),
    "lost-card": ("Lost Social Security card statement", [
        ("name","Full name"),("declaration_date","Date of statement"),
        ("lost_card_statement","Statement about the missing card and available proof"),
        ("case","Case number")]),
    "artists": ("Artists’ Fellowship emergency letter", [
        ("name","Applicant"),("letter_date","Date"),("artist_practice","Art practice and professional history"),
        ("emergency","What happened and when"),("request","Assistance requested and how it would help"),
        ("documentation","Supporting documents included"),("email","Contact email")]),
    "hra-checklist": ("HRA submission checklist", [
        ("name","Applicant"),("case","Case number"),("notice_date","Notice date"),
        ("deadline","Deadline shown on the notice"),("requested_proofs","Exact requests from the notice"),
        ("submission_channel","Submission method"),("receipt","Receipt or confirmation reference")]),
    "housing-prep": ("2010e preparation notes", [
        ("name","Applicant"),("contact","Preferred way to reach you"),
        ("housing_history","Housing history with dates"),("housing_goals","Housing goals and preferences"),
        ("functional_support","Support needs in your own words"),("provider_contacts","Providers to coordinate with"),
        ("assessment_status","Evaluation documents available"),("consent_status","Consent forms to review"),
        ("referral_status","Referral status and next step with case manager")]),
}
PROOFS = ("Request notice", "Photo ID", "Birth certificate", "Housing declaration",
          "Lost-card statement", "Bank statements", "Bills and payment proof",
          "Authorizations", "Evaluation", "ABAWD statement", "SNAP denial", "Submission receipt")


def document(title, fields, values, kind, evidence):
    stream = BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=(612,792), leftMargin=48,rightMargin=48,
                            topMargin=67,bottomMargin=60,title=title)
    heading = ParagraphStyle("heading",fontName="Helvetica-Bold",fontSize=22,leading=27,textColor="#173750",spaceAfter=16)
    label = ParagraphStyle("label",fontName="Helvetica-Bold",fontSize=10,leading=13,textColor="#226457",spaceBefore=8,spaceAfter=3,keepWithNext=True)
    body = ParagraphStyle("body",fontName="Helvetica",fontSize=11,leading=15,textColor="#203447",spaceAfter=5)
    def page(canvas, report):
        canvas.setFont("Helvetica-Bold",9)
        canvas.setFillColorRGB(.1,.29,.35)
        canvas.drawString(48,750,"PRIVATE    /    REVIEW DRAFT")
        canvas.drawRightString(564,750,str(report.page))
        canvas.line(48,737,564,737)
        canvas.setFont("Helvetica",9)
        canvas.drawString(48,34,"Review missing details and attachments before use. No signature applied.")
    story = [Paragraph(title,heading)]
    if kind=="housing-prep":
        story.append(Paragraph("For discussion with the submitting case manager. The application is completed separately.",body))
    if kind=="artists":
        story.append(Paragraph("Dear Artists’ Fellowship Committee,",body))
    for key, prompt in fields:
        value = values.get(key)
        if kind!="artists" or not value:
            story.append(Paragraph(prompt,label))
        if value:
            story.append(Paragraph(escape(value).replace("\n","<br/>"),body))
        else:
            height = 22 if key in ("name","case","email","letter_date","declaration_date","deadline","notice_date","contact","submission_channel","receipt") else 55
            story.append(Paragraph("FIELD_"+key,body))
            story.append(Spacer(1,height-20))
    if kind in ("housing","lost-card"):
        story.extend([Spacer(1,25),Paragraph("Signature ____________________________________    Date ______________",body)])
    if kind=="hra-checklist":
        story.append(Paragraph("Evidence to check against the notice",label))
        for proof in PROOFS:
            state = evidence.get(proof, "Unverified")
            story.append(Paragraph(escape(proof+" — "+state),body))
    doc.build(story,onFirstPage=page,onLaterPages=page)
    raw = stream.getvalue()
    with fitz.open(stream=raw,filetype="pdf") as check:
        if kind=="artists" and len(check)>2:
            raise ValueError("Shorten the emergency letter to two pages")
        if not len(check) or any(not p.get_text().strip() for p in check):
            raise ValueError("Missing PDF content")
    with fitz.open(stream=raw, filetype="pdf") as editable:
        for page in editable:
            locations = []
            for key, prompt in fields:
                if values.get(key):
                    continue
                for rect in page.search_for("FIELD_"+key):
                    locations.append((key, prompt, rect))
                    page.add_redact_annot(rect,fill=(1,1,1))
            if locations:
                page.apply_redactions()
            for key,prompt,rect in locations:
                field = fitz.Widget()
                field.field_name = key
                field.field_label = prompt
                field.field_type = fitz.PDF_WIDGET_TYPE_TEXT
                field.text_fontsize = 9
                field.fill_color = (.93,.96,.98)
                short = key in ("name","case","email","letter_date","declaration_date","deadline","notice_date","contact","submission_channel","receipt")
                if not short:
                    field.field_flags = fitz.PDF_TX_FIELD_IS_MULTILINE
                field.rect = fitz.Rect(48,rect.y0,563,rect.y0+(18 if short else 49))
                page.add_widget(field)
        return editable.tobytes(garbage=3, deflate=True)


def generate(case, values, selected):
    names = selected or list(DOCUMENTS)
    if any(name not in DOCUMENTS for name in names):
        raise ValueError("Unknown document")
    evidence = {}
    index = case/"evidence.json"
    if index.exists():
        for proof, entry in json.loads(index.read_text()).items():
            if proof not in PROOFS:
                raise ValueError("Unknown proof category")
            path = case/"input"/entry["file"]
            if path.resolve().parent != (case/"input").resolve() or path.is_symlink():
                raise ValueError("Invalid evidence location")
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=entry["sha"]:
                evidence[proof] = "Missing or changed"
            else:
                evidence[proof] = "File present · "+path.name
    outputs = {}
    review = {}
    for name in names:
        title, fields = DOCUMENTS[name]
        outputs[name] = document(title,fields,values,name,evidence)
        review[name] = [key for key,_ in fields if not values.get(key)]
    target = case/("documents-"+uuid.uuid4().hex[:10])
    target.mkdir(mode=0o700)
    for name, raw in outputs.items():
        (target/(name+".pdf")).write_bytes(raw)
    (target/"review.json").write_text(json.dumps(review,indent=2))
    return target
