"""Find and fill answer spaces on flat or scanned forms (no fillable boxes).

    python3 flatform.py detect BLANK.pdf --id ID [--pages 3-12] [--out PREVIEW.pdf]
    python3 flatform.py fill ID BLANK.pdf ANSWERS.json OUT.pdf

detect reads the printed form and writes a draft filler, library/drafts/ID.json,
with one entry per answer space and a preview PDF with a rectangle drawn around
each one:

    blue    text space (an underline, a box, or the blank area below a question)
    green   check box
    orange  conditional ("If yes", "if applicable"): only needed when it applies
    red     signature, date signed, witness, office use: never typed

Every space is required unless the form marks it otherwise (this toolkit's rule
and SSA's "do not leave answers blank"). Labels come from the PDF's text when it is
readable, otherwise from Tesseract OCR. Geometry comes from the PDF's vector
lines and boxes, or from the page image for true scans.

fill types each answer into its space (wrapped and shrunk to fit), marks check
boxes with an X, and fills every required space that has no answer with the
filler's default (for SSA forms "Don't know", as SSA instructs) so nothing is
left blank. Defaults and conditionals are listed in the checklist for review.
Signatures are never typed. Nothing is sent.
"""
import argparse
import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:
    import fitz

import autofill

HERE = Path(__file__).resolve().parent
CONDITIONAL = re.compile(r"\bif\W{0,3}(?:yes|no|so|applicable|any|needed|other)\b|\boptional\b|\bnot required\b", re.I)
NEVER = re.compile(r"\b(?:signature|sign here|date signed|witness|office use|for ssa use|ssa use only|staff only|official use)\b", re.I)
QUESTION = re.compile(r"^(?:\d{1,2}\.|[a-z]\.|\(?[a-z]\)|section [a-z])\s", re.I)
READABLE = re.compile(r"^[A-Za-z0-9.,:;()'\"/&?!$%#\-]+$")


# ---------- reading the page ----------

def readable(words):
    """True when the PDF's own text is real words, not an unmapped font."""
    tokens = [w[4] for w in words if w[4].strip()]
    if len(tokens) < 15:
        return False
    good = sum(1 for t in tokens if READABLE.match(t) and re.search(r"[A-Za-z]{2}", t))
    return good / len(tokens) > 0.6


def ocr_words(page, zoom=3):
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY)
    out = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "4", "tsv"], input=pix.tobytes("png"),
                         capture_output=True, check=True, timeout=120).stdout.decode()
    words = []
    for row in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] != "5" or not row["text"].strip() or float(row["conf"]) < 40:
            continue
        x, y, w, h = (int(row[k]) / zoom for k in ("left", "top", "width", "height"))
        words.append((x, y, x + w, y + h, row["text"], int(row["block_num"]), int(row["par_num"]), int(row["line_num"])))
    return words


def lines_of(words):
    """Group words into text lines: (rect, text)."""
    groups = {}
    for w in words:
        groups.setdefault((w[5], w[6], w[7]), []).append(w)
    out = []
    for ws in groups.values():
        ws.sort(key=lambda w: w[0])
        # split a line where there is a wide gap (two columns on one row)
        chunk = [ws[0]]
        for w in ws[1:]:
            if w[0] - chunk[-1][2] > 40:
                out.append(chunk)
                chunk = []
            chunk.append(w)
        out.append(chunk)
    return [(fitz.Rect(min(w[0] for w in c), min(w[1] for w in c), max(w[2] for w in c), max(w[3] for w in c)),
             " ".join(w[4] for w in c)) for c in out]


PROMPT = re.compile(r"^(?:if\b|explain|describe|please|list|what|how|why|when|who|where|name of|date|address|city|state|zip|email|phone)", re.I)


def merge_continuations(text_lines):
    """Join a wrapped label's second line to its first, so the space goes below the whole label."""
    out = []
    for r, t in sorted(text_lines, key=lambda rt: (round(rt[0].y0), rt[0].x0)):
        prev = next((o for o in reversed(out) if 0 <= r.y0 - o[0].y1 < 4 and r.x0 >= o[0].x0 - 2
                     and r.x0 < o[0].x1 and o[0].x0 < r.x1), None)
        if prev and not QUESTION.match(t) and not PROMPT.match(t):
            out[out.index(prev)] = (prev[0] | r, prev[1] + " " + t)
        else:
            out.append((r, t))
    return out


def column(rect, verticals, width):
    """Horizontal bounds for a space: the nearest vertical lines either side, else the margins."""
    hits = [v.x0 for v in verticals if v.y0 - 2 <= rect.y0 and v.y1 + 2 >= rect.y1 - 4]
    left = max([x for x in hits if x <= rect.x0 + 2], default=None)
    right = min([x for x in hits if x >= rect.x0 + 30], default=None)
    return (left + 2 if left is not None else rect.x0), (right - 2 if right is not None else width - 42)


def vector_shapes(page):
    boxes, rules, verticals = [], [], []
    for d in page.get_drawings():
        for item in d["items"]:
            if item[0] == "re":
                r = fitz.Rect(item[1])
                if 6 <= r.width <= 16 and 6 <= r.height <= 16 and abs(r.width - r.height) < 2.5:
                    boxes.append(r)
                elif r.height <= 2 and r.width >= 30:
                    rules.append(fitz.Rect(r.x0, r.y0, r.x1, r.y0))
                elif r.width <= 2 and r.height >= 12:
                    verticals.append(fitz.Rect(r.x0, r.y0, r.x0, r.y1))
                elif r.width >= 30 and r.height >= 14:
                    rules.extend([fitz.Rect(r.x0, r.y0, r.x1, r.y0), fitz.Rect(r.x0, r.y1, r.x1, r.y1)])
                    verticals.extend([fitz.Rect(r.x0, r.y0, r.x0, r.y1), fitz.Rect(r.x1, r.y0, r.x1, r.y1)])
            elif item[0] == "l":
                a, b = item[1], item[2]
                if abs(a.y - b.y) < 1 and abs(a.x - b.x) >= 30:
                    rules.append(fitz.Rect(min(a.x, b.x), a.y, max(a.x, b.x), a.y))
                elif abs(a.x - b.x) < 1 and abs(a.y - b.y) >= 12:
                    verticals.append(fitz.Rect(a.x, min(a.y, b.y), a.x, max(a.y, b.y)))
    return dedupe(boxes), dedupe(rules), dedupe(verticals)


def raster_shapes(page, zoom=2):
    """For true scans: long dark horizontal runs are rules, small hollow squares are check boxes."""
    import numpy as np
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width) < 128
    rules = []
    for y in range(img.shape[0]):
        row = img[y]
        edges = np.flatnonzero(np.diff(np.concatenate(([0], row.astype(np.int8), [0]))))
        for start, end in zip(edges[::2], edges[1::2]):
            if end - start >= 60 * zoom / 2:
                rules.append(fitz.Rect(start / zoom, y / zoom, end / zoom, y / zoom))
    boxes = []
    side = range(int(7 * zoom), int(15 * zoom))
    short = [r for r in dedupe(raster_runs(img, zoom)) if r.width in side]
    for r in short:
        top, left = int(r.y0 * zoom), int(r.x0 * zoom)
        s = int(r.width * zoom)
        if top + s < img.shape[0] and img[top + s - 1, left:left + s].mean() > .8 and img[top:top + s, left].mean() > .8 \
                and img[top + 2:top + s - 2, left + 2:left + s - 2].mean() < .2:
            boxes.append(fitz.Rect(r.x0, r.y0, r.x0 + s / zoom, r.y0 + s / zoom))
    return dedupe(boxes), dedupe(rules), []


def raster_runs(img, zoom):
    import numpy as np
    out = []
    for y in range(img.shape[0]):
        edges = np.flatnonzero(np.diff(np.concatenate(([0], img[y].astype(np.int8), [0]))))
        for start, end in zip(edges[::2], edges[1::2]):
            if 7 * zoom <= end - start <= 15 * zoom:
                out.append(fitz.Rect(start, y, end, y))
    return out


def dedupe(rects, tol=2.5):
    out = []
    for r in sorted(rects, key=lambda r: (round(r.y0), r.x0)):
        if not any(abs(r.x0 - o.x0) < tol and abs(r.y0 - o.y0) < tol and abs(r.x1 - o.x1) < tol for o in out):
            out.append(r)
    return out


# ---------- finding answer spaces ----------

def classify(label):
    if NEVER.search(label):
        return "never"
    if CONDITIONAL.search(label):
        return "conditional"
    return "required"


def spaces(page, words, text_lines, boxes, rules, verticals=()):
    """Return answer spaces on one page."""
    found = []
    width = page.rect.width
    used = set()
    # 1. check boxes: label is the text just right of the box on the same line
    for b in boxes:
        row = sorted((w for w in words if abs((w[1] + w[3]) / 2 - (b.y0 + b.y1) / 2) < 7 and w[0] >= b.x1 - 2),
                     key=lambda w: w[0])
        label, last = [], b.x1
        for w in row:  # the words right after the box, up to the next gap or box
            if w[0] - last > (30 if not label else 8) or any(o.x0 > b.x1 and o.x0 < w[0] for o in boxes
                                                             if abs(o.y0 - b.y0) < 4):
                break
            label.append(w[4])
            last = w[2]
        found.append({"kind": "check", "rect": b, "label": " ".join(label)})
    occupied = [r for r, _ in text_lines] + [s["rect"] for s in found]

    def clear(rect):
        return not any(rect.intersects(o) and (rect & o).get_area() > 4 for o in occupied)

    # 2. underlines: blank space just above a rule, labelled by text to its left on the same row
    for rule in rules:
        if rule.width > width * 0.85:  # full-width rules are section borders, handled below
            continue
        rect = fitz.Rect(rule.x0, rule.y0 - 14, rule.x1, rule.y0 - 1)
        if not clear(rect):
            continue
        inline = [r for r, _ in text_lines if abs(r.y1 - rule.y0) < 10 and r.x1 <= rule.x0 + 4]
        if inline:
            used.add(tuple(max(inline, key=lambda r: r.x1)))
        left = [(r, t) for r, t in text_lines if abs(r.y1 - rule.y0) < 10 and r.x1 <= rule.x0 + 4]
        label = max(left, key=lambda rt: rt[0].x1)[1] if left else ""
        cuts = sorted(v.x0 for v in verticals if rect.x0 + 20 < v.x0 < rect.x1 - 20 and v.y0 <= rect.y0 + 2 and v.y1 >= rect.y1 - 2)
        edges = [rect.x0] + cuts + [rect.x1]
        for a, b in zip(edges, edges[1:]):
            heading = [t for r, t in text_lines if r.y1 < rect.y0 and a <= (r.x0 + r.x1) / 2 <= b]
            found.append({"kind": "text", "rect": fitz.Rect(a + 2, rect.y0, b - 2, rect.y1),
                          "label": label or (heading[-1] if heading and cuts else ""), "lines": 1})
        used.add(id(rule))
    # 3. blank area below a question line, down to the next text line or rule
    page_floor = page.rect.height - 50
    floor = sorted([r.y0 for r, _ in text_lines] + [r.y0 for r in rules] + [b.y0 for b in boxes] + [page_floor])
    for r, t in text_lines:
        if tuple(r) in used:
            continue  # its answer goes on the line beside it
        below = [y for y in floor if y > r.y1 + 2]
        if not below:
            continue
        bottom = min(below) - 2
        in_cell = any(abs(x.y0 - bottom - 2) < 1 for x in rules) and bottom - r.y1 < 45
        big_blank = bottom - r.y1 >= 60 and bottom + 2 < page_floor
        if not (QUESTION.match(t) or PROMPT.match(t) or t.rstrip().endswith(("?", ":", ")")) or in_cell or big_blank):
            continue
        left, right = column(fitz.Rect(r.x0, r.y1 + 2, r.x1, bottom), verticals, width)
        wide = fitz.Rect(max(left, r.x0 - 4) if in_cell else r.x0 + 4, r.y1 + 2, right, bottom)
        narrow = fitz.Rect(r.x0 + 4, r.y1 + 2, min(right, max(r.x1, r.x0 + 250)), bottom)
        rect = wide if clear(wide) else narrow
        if rect.height < 26 and any(r.y1 < b.y0 < r.y1 + 30 for b in boxes):
            continue  # the question is answered by the check boxes just below it
        if rect.height >= 13 and clear(rect):
            found.append({"kind": "text", "rect": rect, "label": t, "lines": max(1, int(rect.height // 12))})
    # an underline inside a question's blank area is the same space: keep the larger one
    texts = [f for f in found if f["kind"] == "text"]
    drop = set()
    for a in texts:
        for b in texts:
            if a is not b and id(b) not in drop and a["rect"].intersects(b["rect"]) \
                    and (a["rect"] & b["rect"]).get_area() > 0.5 * a["rect"].get_area() and a["rect"].get_area() <= b["rect"].get_area():
                if a["label"] and not b["label"]:
                    b["label"] = a["label"]
                drop.add(id(a))
                break
    return [f for f in found if id(f) not in drop]


def question_of(space, text_lines):
    """Nearest question line above or on the same row, so check boxes inherit their question."""
    r = space["rect"]
    above = [(o, t) for o, t in text_lines if o.y0 <= r.y1 and QUESTION.match(t)]
    if not above:
        return ""
    return max(above, key=lambda ot: (ot[0].y0, -abs(ot[0].x0 - r.x0)))[1]


def detect(blank, form_id, pages=None, preview=None):
    fields, methods = [], []
    with fitz.open(blank) as doc:
        selected = pages or range(1, len(doc) + 1)
        for number in selected:
            page = doc[number - 1]
            native = page.get_text("words")
            if readable(native):
                words, method = [(w[0], w[1], w[2], w[3], w[4], w[5], w[6], 0) for w in native], "text"
            else:
                words, method = ocr_words(page), "ocr"
            text_lines = merge_continuations(lines_of(words))
            boxes, rules, verticals = vector_shapes(page)
            if not boxes and not rules:
                boxes, rules, verticals = raster_shapes(page)
                method += "+raster"
            methods.append(f"page {number}: {method}")
            for i, s in enumerate(spaces(page, words, text_lines, boxes, rules, verticals)):
                question = question_of(s, text_lines)
                label = s["label"] if s["kind"] == "text" or not question else f"{question} — {s['label']}"
                need = classify(label if s["kind"] == "text" else s["label"] + " " + question)
                qid = re.match(r"^(\d{1,2})\.", question or "")
                key = f"p{number}-{(qid.group(1) + '-') if qid else ''}{i + 1}"
                fields.append({"key": key, "page": number, "kind": s["kind"], "rect": [round(v, 1) for v in s["rect"]],
                               "label": re.sub(r"\s+", " ", label).strip()[:200], "need": need,
                               **({"lines": s["lines"]} if s["kind"] == "text" else {})})
        if preview:
            colors = {"text": (.1, .35, .85), "check": (.1, .6, .25)}
            for f in fields:
                page = doc[f["page"] - 1]
                color = (.85, .15, .1) if f["need"] == "never" else (.95, .55, .05) if f["need"] == "conditional" else colors[f["kind"]]
                page.draw_rect(fitz.Rect(f["rect"]), color=color, width=.8, dashes="[2] 0" if f["need"] == "conditional" else None)
                page.insert_text((f["rect"][0] + 1, f["rect"][1] + 6), f["key"], fontsize=5, color=color)
            doc.save(preview, garbage=1, deflate=True)
    return {"id": form_id, "title": form_id, "issuer": "", "source": "",
            "blank": {"sha256": autofill.sha256(blank), "pages": None, "fillable": False, "flat": True},
            "reviewed": False, "default": None, "fields": fields, "methods": methods,
            "notes": "Draft from flatform.py detect. Check the preview: merge or drop spaces, fix labels and needs, then set reviewed."}


# ---------- filling ----------

def write_box(page, rect, text, lines=1):
    rect = fitz.Rect(rect)
    for size in (10, 9, 8, 7, 6.5):
        if lines <= 1 or rect.height < 2.2 * size:
            if fitz.get_text_length(text, fontname="helv", fontsize=size) <= rect.width - 4:
                page.insert_text((rect.x0 + 2, rect.y1 - 2.5), text, fontsize=size, fontname="helv", color=(.05, .15, .4))
                return True
            continue
        if page.insert_textbox(rect, text, fontsize=size, fontname="helv", color=(.05, .15, .4)) >= 0:
            return True
    return False


def fill(spec, blank, answers, dest, profile=None):
    """answers: {field key: text, or true for a check box}; profile: confirmed shared answers
    (name, address...) used for fields with a "shared" key. Returns a checklist report."""
    if spec.get("reviewed") is not True:
        raise ValueError(f"{spec['id']} has not been reviewed yet")
    if autofill.sha256(blank) != spec["blank"]["sha256"]:
        raise ValueError("This copy differs from the one the filler was built from")
    report = {"form": spec["id"], "title": spec.get("title"), "filled": [], "defaulted": [], "overflow": [],
              "conditional": [], "manual": [], "missing": [], "held": [], "unmapped": 0}
    default = spec.get("default")
    with fitz.open(blank) as doc:
        pages = list(doc)
        for f in spec["fields"]:
            page, rect, value = pages[f["page"] - 1], f["rect"], answers.get(f["key"])
            if value in (None, "") and f.get("shared"):
                value = autofill.value_for(f["shared"], profile or {}, f.get("format"))
                if f.get("part") and value:  # e.g. area code / number from one phone answer
                    digits = re.sub(r"\D", "", value)
                    value = {"area": digits[:3], "local": f"{digits[3:6]}-{digits[6:10]}"}.get(f["part"], value)
            if f["need"] == "never":
                if value:
                    raise ValueError(f"{f['key']} is a signature or office-use space")
                report["manual"].append(f["label"] or f["key"])
                continue
            if f["kind"] == "check":
                if value is True:
                    r = fitz.Rect(rect)
                    page.draw_line(r.tl + (2, 2), r.br - (2, 2), color=(.05, .15, .4), width=1.2)
                    page.draw_line(fitz.Point(r.x0 + 2, r.y1 - 2), fitz.Point(r.x1 - 2, r.y0 + 2), color=(.05, .15, .4), width=1.2)
                    report["filled"].append({"key": f["key"], "value": "X"})
                continue
            if not value and f["need"] == "conditional":
                report["conditional"].append(f["label"] or f["key"])
                continue
            if not value:
                if default:
                    value = default
                    report["defaulted"].append(f["label"] or f["key"])
                else:
                    report["missing"].append({"key": f["key"], "question": f["label"] or f["key"]})
                    continue
            if not write_box(page, rect, str(value), f.get("lines", 1)):
                report["overflow"].append(f["key"])
                continue
            report["filled"].append({"key": f["key"], "value": autofill.mask(f.get("shared", ""), str(value))[:60]})
        doc.save(dest, garbage=1, deflate=True)
    return report


def questions(spec):
    """Every space grouped by printed question number, for an interview or a review."""
    groups = {}
    for f in spec["fields"]:
        if f["need"] == "never" or f.get("shared"):
            continue
        m = re.match(r"p(\d+)-(\d+)-", f["key"])
        groups.setdefault(f"question {m.group(2)}" if m else f"page {f['page']}", []).append(
            {"key": f["key"], "kind": f["kind"], "need": f["need"], "label": f["label"]})
    return groups


def checklist(report):
    text = autofill.checklist(report)
    extra = []
    if report["defaulted"]:
        extra += ["", "## Filled with the form's default (check these)", ""] + [f"- {d[:100]}" for d in report["defaulted"]]
    if report["conditional"]:
        extra += ["", "## Left blank because they only apply sometimes", ""] + [f"- {d[:100]}" for d in report["conditional"]]
    if report["overflow"]:
        extra += ["", "## Too long for the space (use the Remarks page)", ""] + [f"- {k}" for k in report["overflow"]]
    return text + "\n".join(extra) + ("\n" if extra else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="op", required=True)
    d = sub.add_parser("detect"); d.add_argument("blank"); d.add_argument("--id", required=True)
    d.add_argument("--pages"); d.add_argument("--out")
    f = sub.add_parser("fill"); f.add_argument("id"); f.add_argument("blank"); f.add_argument("answers"); f.add_argument("out")
    f.add_argument("--person", help="private case folder with confirmed name, address and phone")
    q = sub.add_parser("questions"); q.add_argument("id")
    args = ap.parse_args(argv)
    if args.op == "questions":
        print(json.dumps(questions(autofill.load(args.id)), indent=2))
        return
    if args.op == "detect":
        pages = None
        if args.pages:
            a, _, b = args.pages.partition("-")
            pages = range(int(a), int(b or a) + 1)
        spec = detect(args.blank, args.id, pages, args.out)
        print(autofill.save(spec, autofill.LIBRARY / "drafts"))
    else:
        out = Path(args.out)
        if HERE in out.resolve().parents:
            raise SystemExit("Write drafts outside the repository")
        profile = None
        if args.person:
            import forms
            profile = forms.profile(forms.case(args.person))
        report = fill(autofill.load(args.id), args.blank, json.loads(Path(args.answers).read_text()), out, profile)
        out.with_suffix(".md").write_text(checklist(report))
        print(out)


if __name__ == "__main__":
    sys.exit(main())
