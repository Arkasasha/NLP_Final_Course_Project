"""Create a blinded 20-question passage-labeling sheet for a second human."""

import csv
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "data/retrieval_question_worksheet.csv"
MANUALS = ROOT / "data/manuals.csv"
OUTPUT = ROOT / "data/independent_labeling_20.csv"
REVIEWED = ROOT / "data/labeling_20.csv"


def main() -> None:
    with QUESTIONS.open(newline="", encoding="utf-8-sig") as file:
        questions = list(csv.DictReader(file))
    with MANUALS.open(newline="", encoding="utf-8-sig") as file:
        manuals = {row["id"]: row for row in csv.DictReader(file)}
    with REVIEWED.open(newline="", encoding="utf-8-sig") as file:
        previously_reviewed = {row["question_id"] for row in csv.DictReader(file)}

    by_split_intent = defaultdict(list)
    for row in questions:
        if (row["target_answerable"].lower() == "true" and row["gold_section_passage_id"]
                and row["question_id"] not in previously_reviewed):
            by_split_intent[(row["split"], row["target_intent"])].append(row)

    selected, used_gold = [], set()
    for split in ("retrieval_tune", "retrieval_final"):
        intents = sorted({intent for s, intent in by_split_intent if s == split})
        chosen = 0
        while chosen < 10:
            progress = False
            for intent in intents:
                for row in by_split_intent[(split, intent)]:
                    gold = row["gold_section_passage_id"]
                    if gold not in used_gold:
                        selected.append(row)
                        used_gold.add(gold)
                        chosen += 1
                        progress = True
                        break
                if chosen == 10:
                    break
            if not progress:
                raise ValueError(f"Fewer than 10 distinct gold passages in {split}")

    fields = ["question_id", "split", "intent", "question", "source_id", "model", "year", "source_url",
              "independent_page", "independent_passage_id", "evidence_quote", "annotator", "label_notes"]
    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in selected:
            manual = manuals[row["source_id"]]
            writer.writerow({"question_id": row["question_id"], "split": row["split"],
                             "intent": row["target_intent"], "question": row["question"],
                             "source_id": row["source_id"], "model": manual["model"],
                             "year": manual["year"], "source_url": manual["url"]})
    print(f"Wrote {len(selected)} blinded questions to {OUTPUT}")


if __name__ == "__main__":
    main()
