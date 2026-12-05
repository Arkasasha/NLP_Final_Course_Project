"""Clean English vehicle manual text, retaining source page boundaries."""

import csv
import re
import tempfile
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1] / "data" / "automotive"
MANUALS = ROOT / "manuals"
FOLIO = r"\d{1,2}[-–]\d{1,3}"
STAMP = re.compile(r"GMNA-Localizing|enUSA,.*(?:Edition date|Printing)|Edition\d+_new.*\d:\d\d:", re.I)
ID_LINE = re.compile(r"(?:E\d{5,7}|(?:[A-Z]{2}[DI]|W[A-Z]{2})\d{3,5}[A-Z]?)$")
FORD_FIGURE = re.compile(r"E\d{5,7}$")
LIST_ITEM = re.compile(r"^(?:[•●▪]|\d{1,2}[.)](?:\s|$))")


def normalize(text):
    text = unicodedata.normalize("NFC", text)
    text = text.translate(str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi",
                                       "ﬄ": "ffl", "\uf0b7": "•", "\uf0d8": "•", "\xad": ""}))
    return " ".join(text.split())


def join_lines(lines, vocabulary):
    """Repair wrap hyphens when the joined word also occurs in the manual."""
    text = "\n".join(line for line in lines if line)
    def repair(match):
        left, right = match.groups()
        joined = left + right
        return joined if joined.lower() in vocabulary else left + "-" + right
    text = re.sub(r"([A-Za-z]+)-\n([a-z]+)", repair, text)
    return text.replace("\n", " ")


def page_content(page, make, vocabulary):
    """Keep reading order from the native text layer and identify display headings."""
    context = []
    blocks = []
    previous_box = None
    for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]:
        spans = [s for line in block.get("lines", []) for s in line["spans"] if s["text"].strip()]
        if not spans:
            continue
        lines = []
        for line in block["lines"]:
            value = normalize("".join(s["text"] for s in line["spans"]))
            if make in ("Ford", "Lincoln") and FORD_FIGURE.fullmatch(value):
                continue
            if ID_LINE.fullmatch(value) and max(s["size"] for s in line["spans"]) < 8:
                continue
            if value:
                lines.append(value)
        text = join_lines(lines, vocabulary)
        if not text or STAMP.search(text):
            continue
        box = pymupdf.Rect(block["bbox"]) * page.rotation_matrix
        top, bottom = box.y0 / page.rect.height, box.y1 / page.rect.height
        if make in ("Mazda", "Mazda3", "Ford", "Lincoln"):
            if bottom <= (.115 if make.startswith("Mazda") else .105) and len(text.split()) <= 18:
                context.append(text)
                continue
            if top > .86 and re.fullmatch(rf"(?:\*Some models\.\s*)?(?:{FOLIO}|\d{{1,4}})(?:\s*\*Some models\.)?", text):
                if "*Some models." in text:
                    blocks.append(("*Some models.", False))
                    previous_box = None
                continue
        elif make in ("Nissan", "Infiniti"):
            if top > .86 and (m := re.fullmatch(rf"(?:({FOLIO}) (.+)|(.+) ({FOLIO})|({FOLIO}))", text)):
                context.append(m[2] or m[3] or "")
                continue
            if bottom < .105 and text.isupper() and len(text.split()) <= 14:
                context.append(text)
                continue
        elif bottom < .18 and len(lines) >= 2 and (lines[0].isdigit() or lines[-1].isdigit()):
            context.append(" ".join(line for line in lines if not line.isdigit()))
            continue
        is_heading = (len(text.split()) <= 16 and len(text) <= 120 and
                      not text.endswith((".", ":", "!", "?")) and
                      any(c.isalpha() for c in text) and
                      (all(s["flags"] & 16 for s in spans) or
                       (text.isupper() and max(s["size"] for s in spans) >= 9)) and
                      text.upper() not in {"WARNING", "CAUTION", "NOTE", "NOTICE", "IMPORTANT", "DANGER"})
        # Some files encode each printed line as a separate block. Join only
        # continuations in the same column, preserving headings and list items.
        indent = 18 if blocks and re.match(r"^\d+[.)] ", blocks[-1][0]) else 3
        continuous = (not is_heading and previous_box is not None and
                      abs(box.x0 - previous_box.x0) < indent and
                      -2 <= box.y0 - previous_box.y1 < 3 and
                      blocks and not blocks[-1][1] and re.search(r"[a-z,-]$", blocks[-1][0]) and
                      re.match(r"[a-z]", text))
        groups = []
        for line in lines:
            if not groups or LIST_ITEM.match(line):
                groups.append([])
            groups[-1].append(line)
        parts = [join_lines(group, vocabulary) for group in groups]
        if blocks and parts:
            last = re.search(r"([a-zA-Z]+)-$", blocks[-1][0])
            first = re.match(r"([a-z]+)", parts[0])
            word_continues = last and first and (last[1] + first[1]).lower() in vocabulary
            if continuous or word_continues:
                blocks[-1] = (join_lines([blocks[-1][0], parts.pop(0)], vocabulary), blocks[-1][1])
        blocks.extend((part, is_heading) for part in parts)
        previous_box = box
    return " / ".join(dict.fromkeys(t for t in context if t)), blocks


def clean_one(task):
    row, folder = task
    stem = row["file_stem"]
    raw = (MANUALS / (stem + ".txt")).read_text(encoding="utf-8")
    vocabulary = set(re.findall(r"[a-z]+", raw.lower()))
    target = folder / (stem + ".txt")
    last_context = ""
    with pymupdf.open(MANUALS / (stem + ".pdf")) as doc, target.open("w", encoding="utf-8", newline="\n") as out:
        for number, page in enumerate(doc, 1):
            context, blocks = page_content(page, row["model"].split()[0], vocabulary)
            out.write(f"===== PDF page {number} =====\n")
            if context != last_context:
                out.write(("[[Section]] " + context).rstrip() + "\n")
                last_context = context
            for body, heading in blocks:
                out.write(("## " if heading else "") + body + "\n")
            out.write("\n")
    return stem


if __name__ == "__main__":
    with (ROOT.parent / "manuals.csv").open(encoding="utf-8", newline="") as stream:
        manuals = list(csv.DictReader(stream))
    target = ROOT / "clean_txts"
    target.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target) as directory:
        folder = Path(directory)
        with ProcessPoolExecutor(max_workers=4) as pool:
            for stem in pool.map(clean_one, ((r, folder) for r in manuals)):
                print(stem, flush=True)
        for file in folder.iterdir():
            file.replace(target / file.name)
