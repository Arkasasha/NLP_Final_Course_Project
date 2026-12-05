"""Show each sampled source PDF page beside its cleaned page text.

Uses the 60 selections in data/extraction-audit.csv, matching comparison.pdf.
Run from the repository root: python scripts/compare_cleaned_manuals.py
"""

import csv
import html
import re
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "pdf" / "cleaned-manual-comparison.pdf"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def make_page(book, manual, original, cleaned, number, count):
    sheet = book.new_page(width=1100, height=1000)
    title = f"{int(manual['id']):02d}. {manual['model']} ({manual['year']})  |  PDF page {number} of {count}"
    sheet.insert_text((20, 27), title, fontsize=15)
    sheet.insert_text((20, 49), "Original PDF", fontsize=11)
    sheet.insert_text((566, 49), "Cleaned text", fontsize=11)
    pix = original.get_pixmap(matrix=pymupdf.Matrix(1.7, 1.7), alpha=False)
    sheet.insert_image(pymupdf.Rect(18, 60, 545, 974), stream=pix.tobytes("jpeg", jpg_quality=85))
    body = cleaned["clean_text"] or "[No text after cleaning]"
    # Collapse empty display lines so dense extracted tables stay legible.
    # The cleaned CSV remains untouched and retains its exact line breaks.
    body_html = html.escape(re.sub(r"\n{2,}", "\n", body)).replace("\n", "<br>")
    box = pymupdf.Rect(565, 60, 1085, 970)
    spare, scale = sheet.insert_htmlbox(
        box, body_html,
        css="* {font-family: sans-serif; font-size: 10pt; line-height: 1.15;}",
        scale_low=0.25,
    )
    if spare < 0:
        raise ValueError(f"Cleaned text did not fit: {title}")
    footer = f"Page ID: {cleaned['page_id']}  |  Review: {cleaned['review_flag']}  |  Text scale: {scale:.2f}"
    sheet.insert_text((566, 989), footer, fontsize=9)


def main():
    manuals = {row["id"]: row for row in read_csv(ROOT / "data" / "manuals.csv")}
    selections = read_csv(ROOT / "data" / "extraction-audit.csv")
    wanted = {(row["id"], int(row["side_by_side_pdf_page"])) for row in selections}
    cleaned = {}
    with (ROOT / "data" / "cleaned_pages.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["manual_id"], int(row["pdf_page"])
            if key in wanted:
                cleaned[key] = row
    if len(selections) != 60 or len(cleaned) != 60:
        raise ValueError("Expected one selected cleaned page per each of 60 manuals")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as book:
        for selected in selections:
            manual = manuals[selected["id"]]
            number = int(selected["side_by_side_pdf_page"])
            pdf = ROOT / "data" / "automotive" / "manuals" / f"{manual['file_stem']}.pdf"
            with pymupdf.open(pdf) as original:
                make_page(book, manual, original[number - 1],
                          cleaned[(manual["id"], number)], number, len(original))
            print(f"{manual['id']}: PDF page {number}", flush=True)
        book.subset_fonts()
        book.save(OUTPUT, garbage=4, deflate=True)
    print(f"Wrote {len(selections)} comparison pages to {OUTPUT}")


if __name__ == "__main__":
    main()
