"""Build two page-citable passage sets from cleaned automotive manual pages.

Fixed: 240 words with 40-word overlap, independently within each PDF page.
Section-aware: detect headings, group their text, and cap passages at 300 words.
Run from the repository root: python scripts/chunk_manuals.py
"""

import argparse
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "cleaned_pages.csv"
FIELDS = ["passage_id", "source_id", "model", "year", "section", "page",
          "text", "source_url", "chunk_strategy", "page_id", "word_count"]
WORD = re.compile(r"\S+")


def fixed_chunks(text, size, overlap):
    words = list(WORD.finditer(text))
    step = size - overlap
    for start in range(0, len(words), step):
        end = min(start + size, len(words))
        yield text[words[start].start():words[end - 1].end()].strip()
        if end == len(words):
            break


def is_heading(line):
    line = line.strip()
    if not 2 <= len(line.split()) <= 12 or len(line) > 85:
        return False
    if re.search(r"[.!?;:]$|(?:\.\s*){3,}|[©®�@]", line):
        return False
    if re.match(r"^(?:warning|caution|note|figure|table|page)\b", line, re.I):
        return False
    if len(re.findall(r"\d", line)) >= 3:
        return False
    letters = re.findall(r"[A-Za-z][A-Za-z'-]*", line)
    if len(letters) < 2:
        return False
    if line.isupper():
        return True
    capitalized = sum(word[0].isupper() for word in letters)
    return capitalized / len(letters) >= 0.65


def section_chunks(text, inherited, max_words):
    """Return (chunks, ending heading); headings stay as metadata and prefix text."""
    chunks = []
    current = inherited
    body = []

    def flush(heading, lines):
        content = "\n".join(lines).strip()
        if not content:
            return
        prefix = f"{heading}\n" if heading and not (content == heading or content.startswith(heading + "\n")) else ""
        # Split an overlong section at paragraph boundaries where possible.
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", content) if p.strip()]
        group = []
        count = 0
        for paragraph in paragraphs:
            words = len(paragraph.split())
            if group and count + words > max_words:
                chunks.append((heading, prefix + "\n\n".join(group)))
                group, count = [], 0
            if words > max_words:
                if group:
                    chunks.append((heading, prefix + "\n\n".join(group)))
                    group, count = [], 0
                for piece in fixed_chunks(paragraph, max_words, 0):
                    chunks.append((heading, prefix + piece))
            else:
                group.append(paragraph)
                count += words
        if group:
            chunks.append((heading, prefix + "\n\n".join(group)))

    for raw in text.splitlines():
        line = raw.strip()
        if is_heading(line):
            flush(current, body)
            body = [line]
            current = line
        elif line:
            body.append(line)
        elif body and body[-1] != "":
            body.append("")
    flush(current, body)
    return chunks, current


def merge_short_sections(chunks, minimum, maximum):
    merged = []
    group = []
    words = 0
    headings = []

    def emit():
        if group:
            unique = list(dict.fromkeys(h for h in headings if h))
            merged.append((" / ".join(unique[:3]), "\n\n".join(group)))

    for heading, text in chunks:
        count = len(text.split())
        if group and (words >= minimum or words + count > maximum):
            emit()
            group, words, headings = [], 0, []
        group.append(text)
        headings.append(heading)
        words += count
    emit()
    if len(merged) > 1 and len(merged[-1][1].split()) < minimum:
        if len(merged[-2][1].split()) + len(merged[-1][1].split()) <= maximum:
            previous, tail = merged[-2:]
            label = (previous[0] + " / " + tail[0]).strip(" / ")
            merged[-2:] = [(label[:180].rstrip(" /"), previous[1] + "\n\n" + tail[1])]
    return merged


def make_row(page, text, strategy, sequence, section):
    manual = int(page["manual_id"])
    number = int(page["pdf_page"])
    code = "F" if strategy == "fixed_overlap" else "S"
    return {
        "passage_id": f"M{manual:03d}-P{number:04d}-{code}{sequence:03d}",
        "source_id": page["manual_id"], "model": page["model"],
        "year": page["year"], "section": section, "page": number,
        "text": text, "source_url": page["source_url"],
        "chunk_strategy": strategy, "page_id": page["page_id"],
        "word_count": len(text.split()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixed-words", type=int, default=240)
    parser.add_argument("--overlap-words", type=int, default=40)
    parser.add_argument("--section-max-words", type=int, default=300)
    parser.add_argument("--section-min-words", type=int, default=120)
    args = parser.parse_args()
    if not 0 <= args.overlap_words < args.fixed_words or not 1 <= args.section_min_words <= args.section_max_words:
        parser.error("Require 0 <= overlap < fixed words and 1 <= section min <= section max")

    paths = {
        "fixed_overlap": ROOT / "data" / "passages_fixed.csv",
        "section_aware": ROOT / "data" / "passages_section.csv",
    }
    temporary = {kind: path.with_suffix(".csv.part") for kind, path in paths.items()}
    handles = {kind: path.open("w", encoding="utf-8", newline="") for kind, path in temporary.items()}
    try:
        writers = {kind: csv.DictWriter(handle, fieldnames=FIELDS)
                   for kind, handle in handles.items()}
        for writer in writers.values():
            writer.writeheader()
        counts = {kind: 0 for kind in paths}
        last_section = ""
        last_manual = None
        with INPUT.open(encoding="utf-8-sig", newline="") as source:
            for page in csv.DictReader(source):
                if page["manual_id"] != last_manual:
                    last_section = ""
                    last_manual = page["manual_id"]
                body = page["clean_text"].strip()
                if not body:
                    continue
                for i, piece in enumerate(fixed_chunks(body, args.fixed_words, args.overlap_words), 1):
                    writers["fixed_overlap"].writerow(make_row(page, piece, "fixed_overlap", i, ""))
                    counts["fixed_overlap"] += 1
                sections, last_section = section_chunks(body, last_section, args.section_max_words)
                sections = merge_short_sections(sections, args.section_min_words, args.section_max_words)
                if not sections:
                    sections = [(last_section, body)]
                bounded = []
                for heading, piece in sections:
                    bounded.extend((heading, part) for part in fixed_chunks(piece, args.section_max_words, 0))
                for i, (heading, piece) in enumerate(bounded, 1):
                    writers["section_aware"].writerow(make_row(page, piece, "section_aware", i, heading))
                    counts["section_aware"] += 1
    finally:
        for handle in handles.values():
            handle.close()
    for kind, path in paths.items():
        temporary[kind].replace(path)
        print(f"{kind}: {counts[kind]} passages -> {path}")


if __name__ == "__main__":
    main()
