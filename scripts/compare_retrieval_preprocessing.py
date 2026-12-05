"""Controlled BM25 query-stopword ablation on retrieval_tune only.

Both runs use the same section-aware corpus, FTS5 tokenizer, field weights,
30 questions, and exact gold passage IDs. The frozen API is not changed.
"""

import csv
import hashlib
import json
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from scripts.build_retrieval_index import PASSAGES, ensure_index
from scripts.evaluate_bm25 import QUESTIONS, RESULTS, STOPWORDS, WEIGHTS


def query_expression(question, remove_stopwords):
    words = re.findall(r"[A-Za-z0-9]+", question.casefold())
    terms = list(dict.fromkeys(word for word in words
                               if len(word) > 1 and (not remove_stopwords or word not in STOPWORDS)))
    return " OR ".join(f'"{word}"' for word in terms)


def search(connection, expression, gold):
    if not expression:
        return [], None
    weights = ",".join(str(weight) for weight in WEIGHTS)
    sql = (f"SELECT passage_id, page_id, -bm25(passages,{weights}) AS evidence_score "
           "FROM passages WHERE passages MATCH ? ORDER BY bm25(passages," + weights + ")")
    top = []
    gold_rank = None
    for rank, (passage_id, page_id, score) in enumerate(connection.execute(sql, (expression,)), 1):
        if rank <= 5:
            top.append((passage_id, page_id, score))
        if passage_id == gold and gold_rank is None:
            gold_rank = rank
        if gold_rank is not None and rank >= 5:
            break
        if not gold and rank >= 5:
            break
    return top, gold_rank


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    with QUESTIONS.open(encoding="utf-8-sig", newline="") as stream:
        questions = list(csv.DictReader(stream))
    tuning = [row for row in questions if row["split"] == "retrieval_tune"]
    if len(questions) != 60 or len(tuning) != 30 or sum(
        row["target_answerable"] == "true" for row in tuning
    ) != 25:
        raise ValueError("Expected 30 tuning questions with 25 answerable")
    index, count = ensure_index()
    predictions = []
    metrics = []
    timings = {}
    connection = sqlite3.connect(f"file:{index.as_posix()}?mode=ro", uri=True)
    try:
        for choice, remove in (("keep_stopwords", False), ("remove_stopwords", True)):
            ranks = []
            started = time.perf_counter()
            for row in tuning:
                gold = row["gold_section_passage_id"] or None
                if (row["target_answerable"] == "true") != bool(gold):
                    raise ValueError(f"Gold/answerability mismatch: {row['question_id']}")
                expression = query_expression(row["question"], remove)
                top, rank = search(connection, expression, gold)
                if gold:
                    ranks.append(rank)
                predictions.append({"preprocessing": choice, "question_id": row["question_id"],
                                    "answerable": row["target_answerable"], "gold_passage_id": gold or "",
                                    "gold_rank": rank or "", "top1_passage_id": top[0][0] if top else "",
                                    "top5_passage_ids": " ".join(hit[0] for hit in top),
                                    "match_query": expression})
            seconds = round(time.perf_counter() - started, 3)
            timings[choice] = seconds
            denominator = len(ranks)
            metrics.append({"preprocessing": choice, "corpus_passages": count,
                            "tuning_questions": len(tuning), "answerable_scored": denominator,
                            "recall_at_1": sum(rank is not None and rank <= 1 for rank in ranks) / denominator,
                            "recall_at_3": sum(rank is not None and rank <= 3 for rank in ranks) / denominator,
                            "recall_at_5": sum(rank is not None and rank <= 5 for rank in ranks) / denominator,
                            "mrr": sum(1 / rank for rank in ranks if rank is not None) / denominator,
                            "search_seconds": seconds})
    finally:
        connection.close()
    write_csv(RESULTS / "retrieval_preprocessing_comparison.csv", metrics)
    write_csv(RESULTS / "retrieval_preprocessing_predictions.csv", predictions)
    run = {"created_utc": datetime.now(timezone.utc).isoformat(),
           "purpose": "post-final diagnostic of required retrieval preprocessing ablation; not model selection",
           "hypothesis": "Removing common English query words improves exact-passage retrieval by reducing generic matches",
           "scored_split": "retrieval_tune", "final_split_used": False,
           "controlled_settings": {"retriever": "SQLite FTS5 BM25", "chunk_strategy": "section_aware",
                                   "tokenizer": "porter unicode61", "column_weights": list(WEIGHTS),
                                   "query": "OR of unique alphanumeric tokens of length >1",
                                   "corpus_passages": count, "gold_match": "exact passage ID"},
           "changed_choice": "remove versus keep the fixed English query stopword list",
           "inputs_sha256": {"data/retrieval_question_worksheet.csv": hashlib.sha256(QUESTIONS.read_bytes()).hexdigest(),
                             "data/passages_section.csv": hashlib.sha256(PASSAGES.read_bytes()).hexdigest()},
           "timings_seconds": timings, "metrics_artifact": "results/retrieval_preprocessing_comparison.csv"}
    (RESULTS / "retrieval_preprocessing_run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    for row in metrics:
        print(row)


if __name__ == "__main__":
    main()
