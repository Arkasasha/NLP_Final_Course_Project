"""Extract the approved local PDFs. Requires PyMuPDF. Run from the repository root."""

import csv
import re
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1] / "data" / "automotive"
MANUALS = ROOT / "manuals"
EMPTY = "[No extractable text on this page]"
LIGATURES = {n: unicodedata.normalize("NFKC", chr(n)) for n in range(0xFB00, 0xFB07)}
MAZDA_BULLETS = {0xF0B7: "\u2022", 0xF0D8: "\u2022"}


def extract(row):
    stem = row["file_stem"]
    target = MANUALS / (stem + ".txt")
    temporary = target.with_suffix(".txt.part")
    with pymupdf.open(MANUALS / (stem + ".pdf")) as doc, temporary.open("w", encoding="utf-8", newline="\n") as out:
        for number, page in enumerate(doc, 1):
            blocks = page.get_text("blocks")
            body = "\n\n".join(b[4].strip() for b in blocks if b[6] == 0 and b[4].strip())
            body = body.translate(LIGATURES)
            if row["model"].startswith("Mazda"):
                body = body.translate(MAZDA_BULLETS)
                body = re.sub(r"(?m)^Mazda[^\n]*Edition\d[^\n]*\d:\d\d:\d\d\s*$", "", body)
            if number > 1:
                out.write("\n")
            out.write(f"===== PDF page {number} =====\n{body.strip() or EMPTY}\n")
    temporary.replace(target)
    return stem


if __name__ == "__main__":
    with (ROOT.parent / "manuals.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    with ProcessPoolExecutor(max_workers=4) as pool:
        for stem in pool.map(extract, [row for row in rows if not (MANUALS / (row["file_stem"] + ".txt")).exists()]):
            print(stem, flush=True)
