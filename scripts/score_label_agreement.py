"""Score a completed passage-labeling sheet against the original gold passages."""

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheet", type=Path, default=ROOT / "data/labeling_20.csv")
    parser.add_argument("--procedure", choices=("reviewed_proposals", "independent_blind", "ai_assisted"),
                        default="reviewed_proposals", help="How the submitted labels were obtained")
    args = parser.parse_args()
    with args.sheet.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    with (ROOT / "data/retrieval_question_worksheet.csv").open(newline="", encoding="utf-8-sig") as file:
        gold = {row["question_id"]: row for row in csv.DictReader(file)}
    if len(rows) != 20 or len({row["question_id"] for row in rows}) != 20:
        raise ValueError("Expected exactly 20 unique question IDs")

    required = ("independent_page", "independent_passage_id", "evidence_quote", "annotator")
    for row in rows:
        missing = [key for key in required if not row.get(key, "").strip()]
        if missing:
            raise ValueError(f"{row['question_id']}: missing {', '.join(missing)}")
        if row["question_id"] not in gold:
            raise ValueError(f"Unknown question: {row['question_id']}")
        expected_prefix = f"M{int(row['source_id']):03d}-P{int(row['independent_page']):04d}-"
        if not row["independent_passage_id"].startswith(expected_prefix):
            raise ValueError(f"{row['question_id']}: page, source and passage ID disagree")

    exact = same_page = 0
    disagreements = []
    for row in rows:
        original = gold[row["question_id"]]
        passage_match = row["independent_passage_id"] == original["gold_section_passage_id"]
        page_match = row["independent_passage_id"].split("-S")[0] == original["gold_page_id"]
        exact += passage_match
        same_page += page_match
        if not passage_match:
            disagreements.append({"question_id": row["question_id"],
                                  "original_passage_id": original["gold_section_passage_id"],
                                  "independent_passage_id": row["independent_passage_id"],
                                  "same_page": page_match, "adjudicated_passage_id": "", "resolution_note": ""})

    output = args.sheet.parent
    stem = args.sheet.stem
    disagreement_path = output / f"{stem}_disagreements.csv"
    if disagreement_path.exists():
        with disagreement_path.open(newline="", encoding="utf-8-sig") as file:
            previous = {row["question_id"]: row for row in csv.DictReader(file)}
        for row in disagreements:
            old = previous.get(row["question_id"])
            if old and old["original_passage_id"] == row["original_passage_id"] and old["independent_passage_id"] == row["independent_passage_id"]:
                row["adjudicated_passage_id"] = old.get("adjudicated_passage_id", "")
                row["resolution_note"] = old.get("resolution_note", "")
    summary = {"questions": 20, "labeling_procedure": args.procedure,
               "annotators": sorted({row["annotator"].strip() for row in rows}),
               "exact_passage_agreement": exact, "exact_passage_agreement_pct": 100 * exact / 20,
               "same_page_agreement": same_page, "same_page_agreement_pct": 100 * same_page / 20,
               "disagreements": len(disagreements),
               "adjudicated_disagreements": sum(bool(row["adjudicated_passage_id"]) for row in disagreements)}
    (output / f"{stem}_agreement.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    with disagreement_path.open("w", newline="", encoding="utf-8") as file:
        fields = ["question_id", "original_passage_id", "independent_passage_id", "same_page", "adjudicated_passage_id", "resolution_note"]
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(disagreements)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
