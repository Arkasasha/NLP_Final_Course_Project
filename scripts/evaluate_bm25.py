"""Build a SQLite FTS5 BM25 baseline and evaluate the tuning split only.

Run from the repository root: python scripts/evaluate_bm25.py
The 30 reserved final questions are never searched or scored by this script.
"""

import csv
import json
import re
import sqlite3
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
QUESTIONS = DATA / "retrieval_question_worksheet.csv"
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "do",
    "does", "for", "from", "how", "i", "if", "in", "is", "it", "its", "my",
    "of", "on", "or", "should", "the", "their", "them", "there", "these",
    "this", "to", "use", "using", "was", "were", "what", "when", "where",
    "which", "why", "will", "with", "would", "your", "you",
}
WEIGHTS = (0, 0, 3.0, 1.5, 1.5, 1.0)  # id, page, model, year, section, text


def query_terms(question):
    words = re.findall(r"[A-Za-z0-9]+", question.casefold())
    terms = list(dict.fromkeys(w for w in words if len(w) > 1 and w not in STOPWORDS))
    return " OR ".join(f'"{term}"' for term in terms)


def build_index(connection, path):
    connection.execute(
        "CREATE VIRTUAL TABLE passages USING fts5("
        "passage_id UNINDEXED, page_id UNINDEXED, model, year, section, text, "
        "tokenize='porter unicode61')"
    )
    batch = []
    count = 0
    passage_ids = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            batch.append((row["passage_id"], row["page_id"], row["model"],
                          row["year"], row["section"], row["text"]))
            passage_ids.add(row["passage_id"])
            if len(batch) == 500:
                connection.executemany("INSERT INTO passages VALUES (?,?,?,?,?,?)", batch)
                count += len(batch)
                batch.clear()
        if batch:
            connection.executemany("INSERT INTO passages VALUES (?,?,?,?,?,?)", batch)
            count += len(batch)
    connection.commit()
    return count, passage_ids


def search(connection, question, gold_id):
    expression = query_terms(question)
    if not expression:
        return [], None
    weights = ",".join(str(weight) for weight in WEIGHTS)
    sql = (
        "SELECT passage_id, page_id, bm25(passages," + weights + ") AS score "
        "FROM passages WHERE passages MATCH ? ORDER BY score"
    )
    top = []
    gold_rank = None
    for rank, (passage_id, page_id, score) in enumerate(connection.execute(sql, (expression,)), 1):
        if rank <= 5:
            top.append((rank, passage_id, page_id, score))
        if passage_id == gold_id:
            gold_rank = rank
            break
        if gold_id is None and rank >= 5:
            break
    return top, gold_rank


def main():
    with QUESTIONS.open(encoding="utf-8-sig", newline="") as stream:
        all_questions = list(csv.DictReader(stream))
    tuning = [row for row in all_questions if row["split"] == "retrieval_tune"]
    if len(all_questions) != 60 or len(tuning) != 30:
        raise ValueError("Expected 60 questions with exactly 30 in retrieval_tune")
    answerable = [row for row in tuning if row["target_answerable"] == "true"]
    if len(answerable) != 25:
        raise ValueError("Expected 25 answerable tuning questions")
    RESULTS.mkdir(exist_ok=True)
    metrics = []
    predictions = []
    corpus_sizes = {}
    timings = {}

    for strategy, suffix, gold_field in (
        ("fixed_overlap", "fixed", "gold_fixed_passage_id"),
        ("section_aware", "section", "gold_section_passage_id"),
    ):
        with tempfile.TemporaryDirectory(prefix="bm25-") as temporary:
            connection = sqlite3.connect(str(Path(temporary) / "index.db"))
            try:
                connection.execute("PRAGMA journal_mode=OFF")
                connection.execute("PRAGMA synchronous=OFF")
                started = time.perf_counter()
                count, passage_ids = build_index(connection, DATA / f"passages_{suffix}.csv")
                index_seconds = time.perf_counter() - started
                corpus_sizes[strategy] = count
                print(f"Indexed {count} {strategy} passages", flush=True)
                ranks = []
                search_started = time.perf_counter()
                for row in tuning:
                    gold = row[gold_field] or None
                    if gold and gold not in passage_ids:
                        raise ValueError(f"Unknown gold ID {gold} for {row['question_id']}")
                    if row["target_answerable"] == "true" and not gold:
                        raise ValueError(f"Missing gold ID for {row['question_id']}")
                    if row["target_answerable"] == "false" and gold:
                        raise ValueError(f"Unexpected gold ID for {row['question_id']}")
                    top, rank = search(connection, row["question"], gold)
                    if gold:
                        ranks.append(rank)
                    predictions.append({
                        "strategy": strategy, "question_id": row["question_id"],
                        "answerable": row["target_answerable"], "gold_passage_id": gold or "",
                        "gold_rank": rank or "", "top1_passage_id": top[0][1] if top else "",
                        "top1_page_id": top[0][2] if top else "",
                        "top3_passage_ids": " ".join(item[1] for item in top[:3]),
                        "top5_passage_ids": " ".join(item[1] for item in top),
                        "match_query": query_terms(row["question"]),
                    })
                    print(f"  {row['question_id']}: gold rank {rank if gold else 'n/a'}", flush=True)
                search_seconds = time.perf_counter() - search_started
                timings[strategy] = {
                    "index_seconds": round(index_seconds, 3),
                    "search_30_questions_seconds": round(search_seconds, 3),
                }
            finally:
                connection.close()
        metrics.append({
            "strategy": strategy, "corpus_passages": count,
            "tuning_questions": len(tuning), "answerable_scored": len(ranks),
            "unanswerable_unscored": len(tuning) - len(ranks),
            "recall_at_1": sum(rank is not None and rank <= 1 for rank in ranks) / len(ranks),
            "recall_at_3": sum(rank is not None and rank <= 3 for rank in ranks) / len(ranks),
            "recall_at_5": sum(rank is not None and rank <= 5 for rank in ranks) / len(ranks),
            "mrr": sum(1 / rank for rank in ranks if rank is not None) / len(ranks),
        })

    with (RESULTS / "bm25_tuning_metrics.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=metrics[0])
        writer.writeheader()
        writer.writerows(metrics)
    with (RESULTS / "bm25_tuning_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=predictions[0])
        writer.writeheader()
        writer.writerows(predictions)
    run = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "retriever": "SQLite FTS5 BM25 with porter unicode61 tokenizer",
        "query": "OR of unique alphanumeric tokens after stopword removal",
        "column_weights": dict(zip(("passage_id", "page_id", "model", "year", "section", "text"), WEIGHTS)),
        "scored_split": "retrieval_tune",
        "final_split_used": False,
        "metric_denominator": "25 answerable tuning questions; unanswerable questions excluded",
        "gold_match": "exact passage ID",
        "corpus_sizes": corpus_sizes,
        "timings": timings,
        "questions_source": str(QUESTIONS.relative_to(ROOT)),
    }
    (RESULTS / "bm25_tuning_run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    for row in metrics:
        print(row)


if __name__ == "__main__":
    main()
