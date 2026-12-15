"""Propose form answers from what is already known, then confirm them once.

Nothing here is used to fill a form until it is confirmed. Proposals are kept in
the private case folder (CASE_HOME/PERSON/history.json, the same store forms.py
and autofill.py read), each with its source.

    python3 gather.py facts PERSON FACTS.json     # {"key": {"value": "...", "source": "..."}}
    python3 gather.py chase PERSON ACTIVITY.csv   # income sources from a Chase account CSV
    python3 gather.py mail PERSON FOLDER          # identifiers in saved .eml or .txt messages
    python3 gather.py pending PERSON              # proposals waiting for a yes (sensitive values masked)
    python3 gather.py confirm PERSON KEY [KEY..]  # accept proposals exactly as shown

An assistant with email or memory access can write FACTS.json from what it
already knows (for example, contact details from the applicant's own sent mail),
citing a source for each value. Keep FACTS.json and the CSV outside the repository.
"""
import csv
import email
import email.policy
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import forms
from autofill import KEYS, mask

PATTERNS = {
    "cin": re.compile(r"\b(?:CIN|Medicaid (?:ID|number))\W{0,3}([A-Z]{2}\d{5}[A-Z])\b"),
    "hra_case": re.compile(r"\b(?:case (?:number|no\.?|#))\W{0,3}(\d{8}[A-Z]?)\b", re.I),
}


def propose(case, key, value, source):
    if not value or not str(value).strip():
        return None
    history = forms.read(case / "history.json", [])
    if any(h["key"] == key and h["value"] == value for h in history):
        return "known"
    return forms.answer(case, dict(key=key, value=str(value).strip(), source=source, status="proposed"))


def from_facts(case, facts):
    out = {}
    for key, item in facts.items():
        if not item.get("source"):
            raise ValueError(f"{key} needs a source")
        out[key] = propose(case, key, item["value"], item["source"])
    return out


def amount(text):
    return float(re.sub(r"[^\d.\-]", "", text or "0") or 0)


def payer(description):
    text = re.sub(r"\s+", " ", description.upper())
    text = re.sub(r"\b(?:PPD|WEB|ID|CO ENTRY DESCR|ORIG CO NAME|IND NAME|TRN|SEC|DES)\b.*", "", text)
    text = re.sub(r"[^A-Z&' ]+", " ", text)
    return " ".join(text.split()[:4]).title() or "Unknown"


def income_sources(rows, days=90, today=None):
    """Group credits from the last `days` days by payer. Transfers between own accounts are skipped."""
    today = today or date.today()
    start = today - timedelta(days=days)
    groups = defaultdict(list)
    for row in rows:
        when = row.get("Posting Date") or row.get("Transaction Date") or ""
        try:
            posted = datetime.strptime(when.strip(), "%m/%d/%Y").date()
        except ValueError:
            continue
        value = amount(row.get("Amount"))
        desc = row.get("Description", "")
        if posted < start or value <= 0 or re.search(r"TRANSFER FROM|ONLINE TRANSFER|REFUND|REVERSAL|ZELLE FROM", desc, re.I):
            continue
        groups[payer(desc)].append(value)
    months = days / 30.4
    return sorted(({"payer": p, "deposits": len(v), "monthly": round(sum(v) / months, 2)} for p, v in groups.items()),
                  key=lambda g: -g["monthly"])


def from_chase(case, path, today=None):
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    sources = income_sources(rows, today=today)
    if not sources:
        return propose(case, "income_sources", "None in the last 90 days", f"Chase CSV {Path(path).name}")
    text = "; ".join(f"{s['payer']} about ${s['monthly']:.0f}/month ({s['deposits']} deposits)" for s in sources[:6])
    return propose(case, "income_sources", text, f"Chase CSV {Path(path).name}, last 90 days")


def from_mail(case, folder):
    found = {}
    for path in sorted(Path(folder).glob("*")):
        if path.suffix.lower() == ".eml":
            msg = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
            body = msg.get_body(preferencelist=("plain",))
            text = (msg.get("subject", "") + "\n" + (body.get_content() if body else ""))
        elif path.suffix.lower() == ".txt":
            text = path.read_text(errors="replace")
        else:
            continue
        for key, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                found.setdefault(key, (match.group(1), f"message {path.name}"))
    return {key: propose(case, key, value, source) for key, (value, source) in found.items()}


def pending(case):
    confirmed = forms.profile(case)
    latest = {}
    for item in forms.read(case / "history.json", []):
        latest[item["key"]] = item
    return [{"key": k, "value": mask(k, i["value"]), "source": i["source"],
             "replaces": mask(k, confirmed[k]) if k in confirmed and confirmed[k] != i["value"] else None}
            for k, i in latest.items() if i["status"] in ("proposed", "conflict")]


def confirm(case, keys):
    latest = {}
    for item in forms.read(case / "history.json", []):
        latest[item["key"]] = item
    done = []
    for key in keys:
        item = latest.get(key)
        if not item or item["status"] not in ("proposed", "conflict"):
            raise ValueError(f"No proposal for {key}")
        forms.answer(case, dict(key=key, value=item["value"], source=item["source"] + " (confirmed)",
                                status="confirmed", replace=True))
        done.append(key)
    return done


def main(argv):
    op, person, *rest = argv
    case = forms.case(person)
    if op == "facts":
        print(json.dumps(from_facts(case, json.loads(Path(rest[0]).read_text())), indent=2))
    elif op == "chase":
        print(from_chase(case, rest[0]))
    elif op == "mail":
        print(json.dumps(from_mail(case, rest[0]), indent=2))
    elif op == "pending":
        print(json.dumps(pending(case), indent=2))
    elif op == "confirm":
        print(confirm(case, rest))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
