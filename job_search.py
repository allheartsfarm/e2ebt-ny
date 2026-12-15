"""Prepare an editable, unsigned NYC FIA-1021x from a private monthly JSON file."""
import argparse
import hashlib
import json
from datetime import date
from pathlib import Path
from urllib.request import urlopen

import fitz

URL = "https://www.nyc.gov/assets/hra/downloads/pdf/FIA-1021x-E.pdf"
SHA = "bfe1fb688db1880f3b5518d2dd0d64019dfe5f04942db1b2d7c6d1c7cd6a3ed3"
# English 06/05/2026. Coordinates in PDF points from the top left.
COLUMNS = (55, 137, 291, 431, 553)
CAPACITY = (21, 17)


def field(page, key, rect, value="", label=None):
    if not isinstance(value, str) or (value and not value.isprintable()):
        raise ValueError(f"Invalid text for {key}")
    if not value.isascii():
        raise ValueError(f"{key} needs a Unicode-capable font. Fill manually.")
    width = fitz.get_text_length(value or " ", fontname="helv", fontsize=1)
    size = min(10, (rect[2] - rect[0] - 6) / width)
    if size < 7.5:
        raise ValueError(f"Shorten {key} to fit the official form")
    widget = fitz.Widget()
    widget.field_name = key
    widget.field_label = label or key
    widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    widget.field_value = value
    widget.rect = fitz.Rect(rect)
    widget.text_font = "Helv"
    widget.text_fontsize = size
    widget.text_color = (0.03, 0.15, 0.32)
    widget.border_width = 0
    page.add_widget(widget)


def duration(row):
    """Return applicant-reported time and the minimum number of minutes."""
    minutes = row.get("minutes")
    if minutes is None:
        return "", 0
    if type(minutes) is int and 1 <= minutes <= 1440:
        return f"{minutes} min", minutes
    if (isinstance(minutes, list) and len(minutes) == 2
            and all(type(v) is int for v in minutes)
            and 1 <= minutes[0] < minutes[1] <= 1440):
        return f"Est. {minutes[0]}-{minutes[1]} min", minutes[0]
    raise ValueError("Use positive minutes, an estimated [low, high] range, or null")


def validate(data):
    for key in ("name", "case_number"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"Missing {key}")
    rows = data["activities"]
    if not 1 <= len(rows) <= sum(CAPACITY):
        raise ValueError("Provide 1 to 38 activities. Split overflow into another record.")
    for row in rows:
        day = date.fromisoformat(row["date"])
        if day.strftime("%Y-%m") != data["month"]:
            raise ValueError("Activity outside reporting month")
        if not row["activity"].strip() or not row["employer"].strip():
            raise ValueError("Missing activity or contact")
    days = {r["date"] for r in rows}
    daily = data.get("daily_minutes", {})
    if not isinstance(daily, dict) or set(daily) - days:
        raise ValueError("Daily estimates must match activity dates")
    for day in days:
        if day in daily:
            if not duration({"minutes": daily[day]})[1]:
                raise ValueError("Omit unknown daily totals")
            if any(r.get("minutes") is not None for r in rows if r["date"] == day):
                raise ValueError("Do not mix daily and activity times on one date")
        if sum(duration(r)[1] for r in rows if r["date"] == day) > 1440:
            raise ValueError("More than 24 hours on one day")
    return sorted(rows, key=lambda r: r["date"])


def render(data, template):
    rows = validate(data)
    if hashlib.sha256(template).hexdigest() != SHA:
        raise ValueError("Unrecognized blank. Review revision and layout before updating SHA.")
    with fitz.open(stream=template, filetype="pdf") as pdf:
        field(pdf[0], "name", (103, 137, 553, 152), data["name"])
        field(pdf[0], "case_number", (137, 160, 553, 175), data["case_number"])
        index = 0
        for number, capacity in enumerate(CAPACITY, 1):
            page = pdf[number]
            for slot in range(capacity):
                y = 209 + slot * 25.2
                values = [""] * 4
                if index < len(rows):
                    row = rows[index]
                    time_text, _ = duration(row)
                    if row["date"] in data.get("daily_minutes", {}):
                        total = data["daily_minutes"][row["date"]]
                        time_text = "Day: " + duration({"minutes": total})[0]
                        if index and rows[index-1]["date"] == row["date"]:
                            time_text = "In daily total"
                    values = [date.fromisoformat(row["date"]).strftime("%m/%d/%Y"),
                              row["activity"], row["employer"],
                              time_text]
                index += 1
                for col, key in enumerate(("date", "activity", "employer", "time")):
                    rect = (COLUMNS[col]+2, y-9, COLUMNS[col+1]-2, y+9)
                    field(page, f"row{index}_{key}", rect, values[col], f"Row {index} {key}")
        field(pdf[2], "signed_date", (432, 679, 550, 698))
        return pdf.tobytes(garbage=4, deflate=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--blank", type=Path, help="Use a local copy of the official PDF")
    args = parser.parse_args()
    if args.blank:
        template = args.blank.read_bytes()
    else:
        with urlopen(URL, timeout=30) as response:
            template = response.read(10_000_000)
    data = json.loads(args.input.read_text(encoding="utf-8"))
    result = render(data, template)
    with args.output.open("xb") as out:
        out.write(result)
    missing = [i for i, row in enumerate(validate(data), 1) if not row.get("minutes")]
    if data.get("daily_minutes"):
        print("Daily totals only for some dates. Confirm per-activity breakdown before signing.")
    print("Unsigned. Review activities, sign and date. Rows missing time:", missing)


if __name__ == "__main__":
    main()
