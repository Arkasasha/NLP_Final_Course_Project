"""Calibrate BM25 section-aware refusal on retrieval_tune only.

The score is positive -bm25(top passage); answer when score >= threshold.
Balanced answerability accuracy selects a threshold because the tuning set has
25 answerable and only 5 unanswerable questions. No final question is read.
"""

import csv
import json
import sqlite3
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from evaluate_bm25 import DATA, RESULTS, ROOT, WEIGHTS, build_index, query_terms

QUESTIONS = DATA / "retrieval_question_worksheet.csv"
PASSAGES = DATA / "passages_section.csv"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def score_tuning(rows):
    scored = []
    with tempfile.TemporaryDirectory(prefix="refusal-bm25-") as temporary:
        connection = sqlite3.connect(str(Path(temporary) / "index.db"))
        try:
            count, _ = build_index(connection, PASSAGES)
            if count != 51542:
                raise ValueError(f"Expected 51542 section-aware passages, got {count}")
            weights = ",".join(str(weight) for weight in WEIGHTS)
            sql = ("SELECT passage_id, page_id, bm25(passages," + weights + ") AS score "
                   "FROM passages WHERE passages MATCH ? ORDER BY score LIMIT 1")
            for row in rows:
                expression = query_terms(row["question"])
                top = connection.execute(sql, (expression,)).fetchone() if expression else None
                scored.append({"question_id": row["question_id"],
                               "answerable": row["target_answerable"],
                               "top1_passage_id": top[0] if top else "",
                               "top1_page_id": top[1] if top else "",
                               "evidence_score": -top[2] if top else 0.0})
        finally:
            connection.close()
    return scored


def tally(rows, threshold):
    aa = ar = ua = ur = 0
    for row in rows:
        answered = row["evidence_score"] >= threshold
        if row["answerable"] == "true":
            aa += answered
            ar += not answered
        else:
            ua += answered
            ur += not answered
    return {"threshold": threshold, "answered_total": aa + ua,
            "refused_total": ar + ur, "answerable_answered": aa,
            "answerable_wrongly_refused": ar,
            "unanswerable_wrongly_answered": ua,
            "unanswerable_correctly_refused": ur,
            "balanced_accuracy": (aa / (aa + ar) + ur / (ua + ur)) / 2,
            "refusal_precision": ur / (ur + ar) if ur + ar else 0.0,
            "refusal_recall": ur / (ur + ua)}


def main():
    started = time.perf_counter()
    all_questions = read_csv(QUESTIONS)
    tuning = [row for row in all_questions if row["split"] == "retrieval_tune"]
    if len(all_questions) != 60 or len(tuning) != 30:
        raise ValueError("Expected the frozen 30-question retrieval tuning split")
    if sum(row["target_answerable"] == "true" for row in tuning) != 25:
        raise ValueError("Expected 25 answerable and 5 unanswerable tuning questions")
    scored = score_tuning(tuning)
    baseline = {row["question_id"]: row for row in read_csv(
        RESULTS / "bm25_tuning_predictions.csv") if row["strategy"] == "section_aware"}
    if any(row["top1_passage_id"] != baseline[row["question_id"]]["top1_passage_id"]
           for row in scored):
        raise ValueError("Top passages differ from the existing BM25 baseline")
    values = sorted({row["evidence_score"] for row in scored})
    candidates = [values[0] - 1] + [(a + b) / 2 for a, b in zip(values, values[1:])]
    candidates.append(values[-1] + 1)
    sweep = [tally(scored, threshold) for threshold in candidates]
    # Favor balanced answerability accuracy; at a tie, avoid needless refusal.
    best = max(sweep, key=lambda row: (row["balanced_accuracy"],
                                        -row["answerable_wrongly_refused"],
                                        -row["threshold"]))
    for row in scored:
        row["decision"] = "answer" if row["evidence_score"] >= best["threshold"] else "refuse"
        row["decision_correct"] = ((row["answerable"] == "true") ==
                                   (row["decision"] == "answer"))
    write_csv(RESULTS / "refusal_tuning_questions.csv", scored)
    write_csv(RESULTS / "refusal_threshold_sweep.csv", sweep)
    run = {"created_utc": datetime.now(timezone.utc).isoformat(),
           "retriever": "SQLite FTS5 BM25", "chunk_strategy": "section_aware",
           "corpus_passages": 51542, "score": "negative of SQLite bm25 for top passage",
           "higher_score_means": "stronger keyword match",
           "decision": "answer if evidence_score >= threshold; otherwise refuse",
           "selection": "maximize balanced answerability accuracy; tie-break by fewer false refusals",
           "threshold": best["threshold"], "selected_counts": best,
           "scored_split": "retrieval_tune", "tuning_questions": 30,
           "answerable": 25, "unanswerable": 5, "final_split_used": False,
           "important_limit": "A retrieval match score does not verify answer correctness"}
    run["runtime_seconds"] = round(time.perf_counter() - started, 3)
    (RESULTS / "refusal_tuning_run.json").write_text(json.dumps(run, indent=2) + "\n",
                                                      encoding="utf-8")
    print("Chosen threshold:", round(best["threshold"], 4))
    print(best)


if __name__ == "__main__":
    main()
