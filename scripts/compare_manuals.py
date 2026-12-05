"""Verify TXT page numbering and compare samples with each original PDF.

Run after extract_manuals.py. Requires PyMuPDF and pypdf.
"""

import csv
import html
import re
import textwrap
import unicodedata
from collections import Counter

import pymupdf
from pypdf import PdfReader

from extract_manuals import EMPTY, MANUALS, ROOT


def words(text):
    return Counter(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", text).lower()))


def select_pages(doc, bodies):
    interior = range(10, len(doc) - 6)
    prose = min((i for i in interior if len(bodies[i].split()) >= 110),
                key=lambda i: abs(i - len(doc) // 3))
    middle = sorted(interior, key=lambda i: abs(i - len(doc) // 2))
    illustrated = next(i for i in middle if i != prose and len(bodies[i].split()) >= 40
                       and any((b := pymupdf.Rect(img["bbox"])).get_area() > doc[i].rect.get_area() * .035
                               for img in doc[i].get_image_info()))
    # Prefer pages containing physical units and numbers, avoiding indexes and contents.
    units = re.compile(r"\b(?:mm|psi|kpa|kg|lbs?|liters?|km|gal|qt|inches|amps?)\b", re.I)
    numeric = max((i for i in interior if i not in (prose, illustrated)),
                  key=lambda i: (min(len(units.findall(bodies[i])), 30),
                                 len(re.findall(r"\b\d+(?:\.\d+)?\b", bodies[i]))))
    return [prose, illustrated, numeric]


def add_comparison(book, label, page, body):
    sheet = book.new_page(width=1100, height=800)
    sheet.insert_text((20, 27), label, fontsize=15)
    sheet.insert_text((20, 49), "Original PDF", fontsize=11)
    sheet.insert_text((566, 49), "Extracted TXT", fontsize=11)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(1.7, 1.7), alpha=False)
    sheet.insert_image(pymupdf.Rect(18, 60, 545, 784), stream=pix.tobytes("jpeg", jpg_quality=85))
    body = "\n".join(textwrap.fill(line, width=82, replace_whitespace=False) for line in body.splitlines())
    area = pymupdf.Rect(565, 60, 1085, 788)
    free, _ = sheet.insert_htmlbox(area, html.escape(body).replace("\n", "<br>"),
                                   css="* {font-family:sans-serif;font-size:10pt;line-height:1.15;}")
    if free < 0:
        raise ValueError(f"Text does not fit: {label}")


def audit(row, book):
    stem = row["file_stem"]
    chunks = re.split(r"^===== PDF page (\d+) =====\n", (MANUALS / (stem + ".txt")).read_text(encoding="utf-8"), flags=re.M)
    bodies = [b.strip() for b in chunks[2::2]]
    pdf = MANUALS / (stem + ".pdf")
    with pymupdf.open(pdf) as doc, pdf.open("rb") as stream:
        count = len(doc)
        assert list(map(int, chunks[1::2])) == list(range(1, count + 1)), stem
        indices = select_pages(doc, bodies)
        independent = PdfReader(stream)
        assert len(independent.pages) == count, stem
        result = {"id": row["id"], "model": row["model"], "pdf_pages": count,
                  "with_text": sum(b != EMPTY for b in bodies),
                  "empty_pdf_pages": " ".join(str(i+1) for i,b in enumerate(bodies) if b == EMPTY)}
        for kind, i in zip(("prose", "illustration", "numeric"), indices):
            reference = words(independent.pages[i].extract_text() or "")
            overlap = (reference & words(bodies[i])).total()
            result[kind + "_pdf_page"] = i + 1
            result[kind + "_reference_token_coverage_pct"] = round(100 * overlap / reference.total(), 1) if reference else ""
        i = indices[(int(row["id"])-1) % 3]
        result["side_by_side_pdf_page"] = i + 1
        add_comparison(book, f"{row['id']}. {row['model']} ({row['year']})  |  PDF page {i+1} of {count}", doc[i], bodies[i])
        return result


if __name__ == "__main__":
    with (ROOT.parent / "manuals.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    with pymupdf.open() as book:
        results = []
        for row in rows:
            results.append(audit(row, book))
            print(row["id"], row["model"], flush=True)
        book.subset_fonts()
        book.save(ROOT / "comparison.pdf", garbage=4, deflate=True)
    with (ROOT.parent / "extraction-audit.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)
