"""One-time evaluation of the frozen section-aware BM25 baseline on retrieval_final."""

import argparse
import csv
import hashlib
import json
import sqlite3
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from scripts.evaluate_bm25 import DATA, QUESTIONS, RESULTS, ROOT, WEIGHTS, build_index, query_terms, search


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=RESULTS,
                        help="directory for a separate reproduction; original results are never overwritten")
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    output = output_dir / "final_retrieval_run.json"
    if output.exists():
        raise FileExistsError(f"Final evaluation already exists: {output}")
    with QUESTIONS.open(encoding="utf-8-sig", newline="") as stream:
        questions = list(csv.DictReader(stream))
    final = [row for row in questions if row["split"] == "retrieval_final"]
    if len(questions) != 60 or len(final) != 30:
        raise ValueError("Expected 60 questions and 30 reserved final questions")
    passages = DATA / "passages_section.csv"
    calibration = RESULTS / "refusal_tuning_run.json"
    threshold_config = json.loads(calibration.read_text(encoding="utf-8"))
    if threshold_config["chunk_strategy"] != "section_aware" or threshold_config["scored_split"] != "retrieval_tune":
        raise ValueError("Threshold was not tuned on section-aware retrieval_tune")
    threshold = float(threshold_config["threshold"])
    predictions = []
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="bm25-final-") as temporary:
        connection = sqlite3.connect(str(Path(temporary) / "index.db"))
        try:
            count, passage_ids = build_index(connection, passages)
            weights = ",".join(str(weight) for weight in WEIGHTS)
            for row in final:
                gold = row["gold_section_passage_id"] or None
                answerable = row["target_answerable"] == "true"
                if answerable != bool(gold) or (gold and gold not in passage_ids):
                    raise ValueError(f"Invalid gold passage: {row['question_id']}")
                top, rank = search(connection, row["question"], gold)
                expression = query_terms(row["question"])
                score = 0.0
                if expression:
                    hit = connection.execute(
                        f"SELECT -bm25(passages,{weights}) FROM passages WHERE passages MATCH ? ORDER BY bm25(passages,{weights}) LIMIT 1",
                        (expression,),
                    ).fetchone()
                    if hit:
                        score = hit[0]
                refused = score < threshold
                predictions.append({"question_id": row["question_id"], "answerable": answerable,
                                    "gold_passage_id": gold or "", "gold_rank": rank or "",
                                    "top1_passage_id": top[0][1] if top else "",
                                    "top5_passage_ids": " ".join(item[1] for item in top),
                                    "evidence_score": score, "refused": refused})
        finally:
            connection.close()
    positives = [p for p in predictions if p["answerable"]]
    negatives = [p for p in predictions if not p["answerable"]]
    metrics = {f"recall_at_{k}": sum(bool(p["gold_rank"]) and p["gold_rank"] <= k for p in positives) / len(positives) for k in (1, 3, 5)}
    metrics["mrr"] = sum(1 / p["gold_rank"] for p in positives if p["gold_rank"]) / len(positives)
    metrics.update({"answerable_answered": sum(not p["refused"] for p in positives),
                    "answerable_wrongly_refused": sum(p["refused"] for p in positives),
                    "unanswerable_correctly_refused": sum(p["refused"] for p in negatives),
                    "unanswerable_wrongly_answered": sum(not p["refused"] for p in negatives)})
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "final_retrieval_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=predictions[0])
        writer.writeheader()
        writer.writerows(predictions)
    run = {"created_utc": datetime.now(timezone.utc).isoformat(),
           "evaluation_kind": "original" if output_dir == RESULTS.resolve() else "reproduction",
           "split": "retrieval_final",
           "questions": 30, "answerable": len(positives), "unanswerable": len(negatives),
           "retriever": "SQLite FTS5 BM25", "chunk_strategy": "section_aware",
           "preprocessing": "cleaned passages; OR of unique alphanumeric query terms after stopword removal",
           "column_weights": WEIGHTS, "threshold": threshold, "corpus_passages": count,
           "inputs_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in (QUESTIONS, passages, calibration)},
           "metrics": metrics, "runtime_seconds": round(time.perf_counter() - started, 3)}
    output.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(run, indent=2))


if __name__ == "__main__":
    main()
