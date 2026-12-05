"""Conservatively clean extracted owner manuals, retaining one row per PDF page.

Run from the repository root with: python scripts/clean_pages.py
Uses only the Python standard library. Raw TXT and PDF files are never modified.
"""

import csv
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "automotive" / "manuals"
OUTPUT = ROOT / "data" / "cleaned_pages.csv"
MARKER = re.compile(r"(?m)^===== PDF page (\d+) =====\r?\n")
EMPTY = "[No extractable text on this page]"
GM_STAMP = re.compile(r"^.+ Owner Manual \(GMNA-Localizing-.+$")
PRODUCTION = re.compile(r"^(?:Part Number:|Printing:|Publication No\.).*$", re.I)
PAGE_NUMBER = re.compile(r"^(?:\d{1,4}|Page \d{1,4})$", re.I)
TOC = re.compile(r"(?:\.\s*){5,}\d{1,4}$")
MOJIBAKE = {
    "â€™": "’", "â€˜": "‘", "â€œ": "“", "â€\x9d": "”",
    "â€“": "–", "â€”": "—", "â€¦": "…", "Â©": "©",
    "Â®": "®", "Â°": "°", "Â ": " ", "Ã—": "×",
}


def repair_encoding(text):
    for bad, good in MOJIBAKE.items():
        text = text.replace(bad, good)
    return unicodedata.normalize("NFKC", text)


def split_pages(text):
    parts = MARKER.split(text)
    if parts[0].strip():
        raise ValueError("Text before first PDF page marker")
    return [(int(parts[i]), parts[i + 1]) for i in range(1, len(parts), 2)]


def candidate_furniture(body):
    lines = [repair_encoding(line).strip() for line in body.splitlines() if line.strip()]
    return lines[:2] + lines[-2:]


def running_furniture(pages):
    counts = Counter()
    for _, body in pages:
        counts.update(set(candidate_furniture(body)))
    limit = max(8, round(len(pages) * 0.12))
    return {
        line for line, count in counts.items()
        if count >= limit and len(line) <= 100
        and not line.startswith(("WARNING", "CAUTION", "NOTE"))
        and not TOC.search(line)
    }


def clean_page(body, furniture):
    if body.strip() == EMPTY:
        return "", "empty_extraction", 0
    lines = body.splitlines()
    nonblank = [i for i, line in enumerate(lines) if line.strip()]
    edge = set(nonblank[:2] + nonblank[-2:])
    kept = []
    removed = 0
    for i, raw in enumerate(lines):
        line = repair_encoding(raw).replace("\u00ad", "").strip()
        line = re.sub(r"[ \t]+", " ", line)
        if GM_STAMP.match(line) or PRODUCTION.match(line):
            removed += 1
            continue
        if i in edge and (line in furniture or PAGE_NUMBER.fullmatch(line)):
            removed += 1
            continue
        kept.append(line)
    text = "\n".join(kept)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    # Join only an obvious word broken across a line; other line breaks preserve
    # lists, warnings, tables, and the original reading order for later review.
    text = re.sub(r"(?<=\w)-\n(?=[a-z])", "", text)
    status = "cleaned" if text else "empty_after_cleaning"
    return text, status, removed


def main():
    with (ROOT / "data" / "manuals.csv").open(encoding="utf-8-sig", newline="") as f:
        manuals = list(csv.DictReader(f))
    with (ROOT / "data" / "page-review.csv").open(encoding="utf-8-sig", newline="") as f:
        reviews = {(r["id"], int(r["pdf_page"])): r["rating"] for r in csv.DictReader(f)}
    temporary = OUTPUT.with_suffix(".csv.part")
    fields = ["page_id", "manual_id", "model", "year", "pdf_page", "section",
              "clean_text", "source_url", "text_status", "review_flag",
              "needs_pdf_review", "removed_furniture_lines"]
    total = 0
    with temporary.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for manual in manuals:
            stem = manual["file_stem"]
            pages = split_pages((RAW / f"{stem}.txt").read_text(encoding="utf-8-sig"))
            furniture = running_furniture(pages)
            for number, body in pages:
                text, status, removed = clean_page(body, furniture)
                rating = reviews.get((manual["id"], number), "unreviewed")
                suspicious = bool(re.search(r"â€|Ã.|Â.|\ufffd", text))
                needs_review = rating in {"red", "yellow"} or suspicious or status != "cleaned"
                writer.writerow({
                    "page_id": f"M{int(manual['id']):03d}-P{number:04d}",
                    "manual_id": manual["id"], "model": manual["model"],
                    "year": manual["year"], "pdf_page": number, "section": "",
                    "clean_text": text, "source_url": f"{manual['url']}#page={number}",
                    "text_status": status, "review_flag": rating,
                    "needs_pdf_review": str(needs_review).lower(),
                    "removed_furniture_lines": removed,
                })
                total += 1
            print(f"{manual['id']}: {stem}: {len(pages)} pages", flush=True)
    temporary.replace(OUTPUT)
    print(f"Wrote {total} page rows to {OUTPUT}")


if __name__ == "__main__":
    main()
