"""Reusable fillers for any PDF form an applicant is sent.

Every form gets one saved filler in library/FORM_ID.json. A filler maps the
form's own fields to the shared answer keys in keys.json, so the same answers
fill every form, and anyone who receives the same form can reuse the filler
with their own answers. Fillers hold no personal data.

    python3 autofill.py learn BLANK.pdf --id ID --title T --issuer I   # write library/ID.json for a new form
    python3 autofill.py inbox FOLDER [--write]   # match PDFs to saved fillers, draft fillers for new ones
    python3 autofill.py fill ID PERSON --blank BLANK.pdf [--allow ssn,cin]   # private draft + checklist
    python3 autofill.py ask ID PERSON            # next unanswered question for that form
    python3 autofill.py list                     # saved fillers

Answers come from the private case folder used by forms.py (CASE_HOME/PERSON,
confirmed answers only). gather.py proposes answers from email exports, bank
CSVs and known facts; nothing is used until it is confirmed.

Rules: signatures, initials, dates signed, attestations, provider, referrer and
agency sections always stay blank. Sensitive keys (SSN, CIN, Medicare, case
number) are written only with --allow and are masked in every log and checklist.
Existing answers on a form are never overwritten. Nothing is sent or submitted.
"""
import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz

HERE = Path(__file__).resolve().parent
LIBRARY = HERE / "library"
KEYS = json.loads((HERE / "keys.json").read_text())
PROTECTED = re.compile(KEYS["protected"], re.I)
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,69}")
TEXT, CHECK, COMBO = fitz.PDF_WIDGET_TYPE_TEXT, fitz.PDF_WIDGET_TYPE_CHECKBOX, fitz.PDF_WIDGET_TYPE_COMBOBOX


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def normalize(label):
    label = re.sub(r"([a-z])([A-Z])", r"\1 \2", label or "")
    label = re.sub(r"\[\d+\]|_\d+$", " ", label)
    label = re.sub(r"([A-Za-z])(\d)", r"\1 \2", label)  # Witness1 -> Witness 1
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9#']+", " ", label.lower())).strip()


def classify(label):
    """Return the shared key a field label means, None if unknown, or 'protected'."""
    text = normalize(label)
    if not text:
        return None
    if PROTECTED.search(text):
        return "protected"
    for key, spec in KEYS["keys"].items():
        if any(re.fullmatch(p, text) for p in spec["labels"]):
            return key
    return None


def mask(key, value):
    if not value:
        return value
    if KEYS["keys"].get(key, {}).get("sensitive"):
        digits = re.sub(r"\W", "", str(value))
        return "*" * max(len(digits) - 4, 0) + digits[-4:] if len(digits) > 4 else "****"
    return value


def short_name(name):
    """Last segment of an XFA-style name such as form1[0].Page1[0].Email[0]."""
    return re.sub(r"\[\d+\]", "", (name or "").split(".")[-1])


def short_label(item):
    text = re.sub(r"\s+", " ", item.get("label") or short_name(item["name"])).strip()
    return text if len(text) <= 90 else text[:87].rsplit(" ", 1)[0] + "..."


def describe(widget):
    return {"name": widget.field_name, "label": widget.field_label or "", "type": widget.field_type_string}


def learn(blank, form_id, title="", issuer="", source=""):
    """Draft a filler from a blank PDF. The result is marked unreviewed."""
    if not ID.fullmatch(form_id):
        raise ValueError("Use a short ID such as ssa-827 or vns-health-home")
    fields, manual, unmapped, seen = [], [], [], set()
    with fitz.open(blank) as doc:
        if doc.needs_pass or not doc.is_pdf:
            raise ValueError("Locked or not a PDF")
        prefilled = []
        for page in doc:
            seen = set()  # a key repeated on the same page is usually another person's section
            for w in page.widgets():
                info = dict(describe(w), page=page.number + 1)
                if w.field_value not in (None, "", "Off") and w.field_type in (TEXT, CHECK):
                    prefilled.append(info["name"])
                if w.field_type == fitz.PDF_WIDGET_TYPE_SIGNATURE:
                    manual.append(dict(info, reason="signature"))
                    continue
                label = w.field_label or ""
                key = classify(label) or classify(short_name(w.field_name))
                if key == "protected" or PROTECTED.search(normalize(short_name(w.field_name))):
                    manual.append(dict(info, reason="protected: signer, initials, provider or agency section"))
                elif key and re.search(r"_\d+$", short_name(w.field_name)):
                    # Form tools number repeated labels (Phone_2): another contact's box.
                    unmapped.append(dict(info, reason=f"numbered repeat of {key}; probably another person's section"))
                elif key and w.field_type in (TEXT, COMBO) and key not in seen:
                    seen.add(key)
                    fields.append({"page": info["page"], "widget": w.field_name, "key": key,
                                   **({"format": KEYS["keys"][key]["format"]} if "format" in KEYS["keys"][key] else {})})
                elif key and key in seen:
                    unmapped.append(dict(info, reason=f"repeats {key}; probably another person's section"))
                else:
                    unmapped.append(dict(info, reason="no shared key yet"))
        pages = len(doc)
        native = sum(1 for p in doc for _ in p.widgets())
    return {
        "id": form_id, "title": title or form_id, "issuer": issuer, "source": source,
        "blank": {"sha256": sha256(blank), "pages": pages, "fillable": native > 0},
        "reviewed": False,
        "fields": fields,
        "custom": {},
        "manual": manual,
        "unmapped": unmapped,
        "prefilledInBlank": prefilled,
        "notes": ("No fillable fields. Use forms.py discover for printed labels, or fill by hand."
                  if not native else "Check each mapping against the printed form, then set reviewed to true."),
    }


def load(form_id):
    path = LIBRARY / f"{form_id}.json"
    if not ID.fullmatch(form_id) or not path.exists():
        raise ValueError(f"No saved filler named {form_id}")
    return json.loads(path.read_text())


def save(spec, folder=LIBRARY):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{spec['id']}.json"
    path.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
    return path


def question(spec, key):
    return spec.get("custom", {}).get(key) or KEYS["keys"].get(key, {}).get("question") or key


def value_for(key, answers, fmt=None):
    if key == "today":
        v = datetime.date.today().isoformat()
    elif key == "full_name" and not answers.get(key):
        parts = [answers.get(k) for k in ("first_name", "middle_name", "last_name")]
        v = " ".join(p for p in parts if p) if answers.get("first_name") and answers.get("last_name") else None
    elif key == "address" and not answers.get(key) and answers.get("street"):
        unit = f" {answers['apt']}" if answers.get("apt") else ""
        tail = ", ".join(p for p in (answers.get("city"), " ".join(x for x in (answers.get("state"), answers.get("zip")) if x)) if p)
        v = f"{answers['street']}{unit}" + (f", {tail}" if tail else "")
    else:
        v = answers.get(key)
    if v and fmt == "date":
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(v))
        if m:
            v = f"{m[2]}/{m[3]}/{m[1]}"
    return v


def fill(spec, blank, answers, dest, allow=(), require_review=True):
    """Fill confirmed answers into a copy of the blank. Returns the checklist."""
    if spec["blank"].get("flat"):
        raise ValueError(f"{spec['id']} is a flat form. Use: python3 flatform.py fill {spec['id']} ...")
    if require_review and spec.get("reviewed") is not True:
        raise ValueError(f"{spec['id']} has not been reviewed yet. Check library/{spec['id']}.json first.")
    automatic = False
    if spec["blank"].get("sha256") is None:
        # Public forms change editions. Map this copy by its labels, limited to
        # the keys the saved filler expects, and flag the result for review.
        if require_review:
            raise ValueError(f"{spec['id']} maps fields by label. Rerun with --new-edition-ok and check every page.")
        found = learn(blank, spec["id"])
        wanted = set(spec.get("expect", [])) or None
        fields = [f for f in found["fields"] if wanted is None or f["key"] in wanted]
        # Agencies keep short box names across editions (Name, Birthday) even when
        # the tooltip changes, so the filler can also name boxes directly.
        mapped = {(f["page"], f["widget"]) for f in fields}
        with fitz.open(blank) as doc:
            for page in doc:
                for w in page.widgets():
                    key = spec.get("byName", {}).get(short_name(w.field_name))
                    if (key and (page.number + 1, w.field_name) not in mapped and w.field_type == TEXT
                            and not PROTECTED.search(normalize(short_name(w.field_name)))
                            and key not in {f["key"] for f in fields if f["page"] == page.number + 1}):
                        fields.append({"page": page.number + 1, "widget": w.field_name, "key": key, "named": True,
                                       **({"format": KEYS["keys"][key]["format"]} if "format" in KEYS["keys"].get(key, {}) else {})})
        used = {f["widget"] for f in fields}
        spec = dict(spec, fields=fields, manual=[m for m in found["manual"] if m["name"] not in used],
                    unmapped=found["unmapped"])
        automatic = True
    elif sha256(blank) != spec["blank"]["sha256"]:
        raise ValueError("This blank is a different edition from the saved filler. Run learn on it and review.")
    allow = set(allow)
    report = {"form": spec["id"], "title": spec.get("title"), "filled": [], "missing": [], "held": [],
              "manual": [short_label(m) for m in spec.get("manual", [])],
              "unmapped": len(spec.get("unmapped", []))}
    if automatic:
        report["warning"] = "Fields were matched by label on this edition. Check every filled box before use."
        missing = sorted(set(spec.get("expect", [])) - {f["key"] for f in spec["fields"]})
        if missing:
            report["notFound"] = missing
    with fitz.open(blank) as doc:
        pages = list(doc)  # widgets stay bound only while their page object is alive
        widgets = {(p.number + 1, w.field_name): w for p in pages for w in p.widgets()}
        for field in spec["fields"]:
            key = field["key"]
            w = widgets.get((field["page"], field["widget"]))
            if w is None:
                raise ValueError(f"Field {field['widget']} not found on page {field['page']}")
            # A box named directly in a reviewed filler may carry a long tooltip that
            # quotes the form's legal text; its own name must still be unprotected.
            label_hit = PROTECTED.search(normalize(w.field_label or "")) and not field.get("named")
            if label_hit or PROTECTED.search(normalize(short_name(w.field_name))):
                raise ValueError(f"Refusing protected field {w.field_name}")
            if KEYS["keys"].get(key, {}).get("sensitive") and key not in allow:
                report["held"].append(key)
                continue
            value = value_for(key, answers, field.get("format"))
            if field.get("kind") == "check":
                if w.field_type != CHECK:
                    raise ValueError(f"{w.field_name} is not a checkbox")
                if value is None:
                    report["missing"].append({"key": key, "question": question(spec, key)})
                    continue
                if str(value).lower() == str(field.get("when", "yes")).lower():
                    w.field_value = w.on_state() or True
                    w.update()
                    report["filled"].append({"key": key, "value": "checked"})
                continue
            if not value:
                report["missing"].append({"key": key, "question": question(spec, key)})
                continue
            if str(w.field_value or "").strip() not in ("", "Off"):
                report["held"].append(key + " (already filled on the form)")
                continue
            value = str(value)
            if w.field_type == COMBO:
                options = [o if isinstance(o, str) else o[0] for o in (w.choice_values or [])]
                exact = [o for o in options if o.lower() == value.lower()]
                partial = [o for o in options if value.lower() in o.lower()]
                match = exact[0] if exact else partial[0] if len(partial) == 1 else None
                if not match:
                    report["missing"].append({"key": key, "question": question(spec, key) + f" (choose one of: {', '.join(options)})"})
                    continue
                value = match
            elif w.text_maxlen and len(value) > w.text_maxlen:
                report["missing"].append({"key": key, "question": question(spec, key) + " (too long for this box)"})
                continue
            w.field_value = value
            w.update()
            report["filled"].append({"key": key, "value": mask(key, value)})
        report["missing"] = list({m["key"]: m for m in report["missing"]}.values())
        doc.save(dest, garbage=1, deflate=True)
    with fitz.open(dest) as check:
        names = {w.field_name: w.field_value for p in check for w in p.widgets()}
        for field in spec["fields"]:
            entry = next((f for f in report["filled"] if f["key"] == field["key"]), None)
            if entry and field.get("kind") != "check" and not names.get(field["widget"]):
                raise ValueError(f"Readback failed for {field['key']}")
    return report


def checklist(report):
    lines = [f"# {report['title']} — private draft checklist", "",
             "Draft only. Nothing was signed, sent or submitted.", ""]
    if report.get("warning"):
        lines += [f"**{report['warning']}**", ""]
    lines += ["## Filled", ""] + ([f"- {f['key']}: {f['value']}" for f in report["filled"]] or ["- nothing yet"])
    if report["missing"]:
        lines += ["", "## Still needed", ""] + [f"- {m['question']}" for m in report["missing"]]
    if report["held"]:
        lines += ["", "## Held back (sensitive or already on the form)", ""] + [f"- {h}" for h in report["held"]]
    if report.get("notFound"):
        lines += ["", "## Boxes this edition did not let me find (fill by hand)", ""] + [f"- {question({}, k)}" for k in report["notFound"]]
    if report["manual"]:
        lines += ["", "## For the applicant or the organization to complete", ""] + [f"- {m}" for m in report["manual"]]
    if report["unmapped"]:
        lines += ["", f"{report['unmapped']} other boxes (check boxes, narrative answers or other people's sections) need a person to read them."]
    return "\n".join(lines) + "\n"


def library():
    return sorted((json.loads(p.read_text()) for p in LIBRARY.glob("*.json")), key=lambda s: s["id"])


def inbox(folder, write=False):
    """Match every PDF in a private folder to a saved filler or draft a new one."""
    known = {s["blank"]["sha256"]: s["id"] for s in library()}
    drafts = LIBRARY / "drafts"
    if drafts.exists():
        known.update({json.loads(p.read_text())["blank"]["sha256"]: "drafts/" + p.stem for p in drafts.glob("*.json")})
    results = []
    for pdf in sorted(Path(folder).glob("*.[pP][dD][fF]")):
        digest = sha256(pdf)
        if digest in known:
            results.append({"file": pdf.name, "filler": known[digest], "status": "known"})
            continue
        # File names often carry the applicant's name, so drafts are named by hash
        # and titled from the PDF's own metadata only.
        form_id = f"form-{digest[:10]}"
        try:
            with fitz.open(pdf) as doc:
                title = re.sub(r"\s+", " ", (doc.metadata or {}).get("title") or "").strip()[:80]
            spec = learn(pdf, form_id, title=title or "New form (add a title when reviewing)")
        except Exception as exc:
            results.append({"file": pdf.name, "status": "error", "error": str(exc)})
            continue
        known[digest] = "drafts/" + form_id
        entry = {"file": pdf.name, "filler": "drafts/" + form_id, "status": "new",
                 "mapped": len(spec["fields"]), "manual": len(spec["manual"]), "unmapped": len(spec["unmapped"])}
        if spec["prefilledInBlank"]:
            entry["warning"] = "This copy already has answers in it. Ask the sender for a clean blank."
        if not spec["blank"]["fillable"]:
            entry["warning"] = "No fillable boxes. Use forms.py discover or fill by hand."
        if write:
            save(spec, drafts)
        results.append(entry)
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="op", required=True)
    a = sub.add_parser("learn"); a.add_argument("blank"); a.add_argument("--id", required=True)
    a.add_argument("--title", default=""); a.add_argument("--issuer", default=""); a.add_argument("--source", default="")
    a.add_argument("--print", action="store_true", help="print instead of saving to library/drafts")
    b = sub.add_parser("inbox"); b.add_argument("folder"); b.add_argument("--write", action="store_true")
    c = sub.add_parser("fill"); c.add_argument("id"); c.add_argument("person"); c.add_argument("--blank", required=True)
    c.add_argument("--allow", default="", help="comma-separated sensitive keys to write, e.g. ssn,cin")
    c.add_argument("--ask", default="", help="sensitive keys to type in a hidden prompt for this fill only, e.g. ssn")
    c.add_argument("--out"); c.add_argument("--new-edition-ok", action="store_true")
    d = sub.add_parser("ask"); d.add_argument("id"); d.add_argument("person")
    sub.add_parser("list")
    args = ap.parse_args(argv)
    if args.op == "learn":
        spec = learn(args.blank, args.id, args.title, args.issuer, args.source)
        print(json.dumps(spec, indent=2) if args.print else save(spec, LIBRARY / "drafts"))
    elif args.op == "inbox":
        print(json.dumps(inbox(args.folder, args.write), indent=2))
    elif args.op == "list":
        for s in library():
            print(f"{s['id']:28} {'reviewed' if s.get('reviewed') else 'UNREVIEWED':10} {len(s['fields']):3} fields  {s.get('title','')}")
    else:
        import forms
        case = forms.case(args.person)
        answers = forms.profile(case)
        spec = load(args.id)
        if args.op == "ask":
            for field in spec["fields"]:
                if not value_for(field["key"], answers):
                    print(json.dumps({"key": field["key"], "question": question(spec, field["key"])}))
                    return
            print(json.dumps(None))
            return
        out = Path(args.out) if args.out else case / f"{args.id}-draft.pdf"
        if HERE in out.resolve().parents:
            raise SystemExit("Write drafts outside the repository")
        allow = [k for k in args.allow.split(",") if k]
        for key in [k for k in args.ask.split(",") if k]:
            if not KEYS["keys"].get(key, {}).get("sensitive"):
                raise SystemExit(f"--ask is only for sensitive keys such as ssn, not {key}")
            import getpass
            # Typed without echo, kept in memory for this one fill, never saved or logged.
            value = getpass.getpass(f"{question(spec, key)} (hidden, used once, not saved): ").strip()
            if value:
                answers = dict(answers, **{key: value})
                allow.append(key)
        report = fill(spec, args.blank, answers, out, allow, require_review=not args.new_edition_ok)
        out.with_suffix(".md").write_text(checklist(report))
        print(out)


if __name__ == "__main__":
    sys.exit(main())
