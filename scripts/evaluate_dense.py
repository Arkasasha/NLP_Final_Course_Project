"""Index all passages with multilingual E5 and evaluate retrieval_tune only.

Usage: .venv\\Scripts\\python.exe scripts\\evaluate_dense.py
Dependencies: sentence-transformers, torch, numpy. Corpus embeddings are cached
under results/dense_cache so an interrupted run resumes at the last batch.
"""

import csv
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
CACHE = RESULTS / "dense_cache"
MODEL_ID = "intfloat/multilingual-e5-small"
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def passage_input(row):
    # BM25 indexes these same searchable fields. Keep the vehicle context in
    # dense input while prefixing the entire document string as E5 requires.
    parts = [row["year"], row["model"], row["section"], row["text"]]
    return PASSAGE_PREFIX + " ".join(part.strip() for part in parts if part.strip())


def load_model():
    from sentence_transformers import SentenceTransformer
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        torch.set_num_threads(min(8, os.cpu_count() or 1))
    print(f"Loading {MODEL_ID} on {device}", flush=True)
    snapshot = ROOT / "models" / "models--intfloat--multilingual-e5-small" / "snapshots" / MODEL_REVISION
    model = SentenceTransformer(MODEL_ID, cache_folder=str(ROOT / "models"),
                                revision=MODEL_REVISION, device=device,
                                local_files_only=snapshot.exists())
    model.max_seq_length = 512
    return model, device


def encode_corpus(model, rows, path, batch_size, strategy):
    CACHE.mkdir(parents=True, exist_ok=True)
    state_path = CACHE / f"{strategy}.json"
    vector_path = CACHE / f"{strategy}.npy"
    fingerprint = sha256(path)
    dimension = model.get_embedding_dimension()
    expected = {"model_id": MODEL_ID, "model_revision": MODEL_REVISION,
                "source_sha256": fingerprint,
                "passage_count": len(rows), "dimension": dimension,
                "format": "passage: {year} {model} {section} {text}",
                "normalized": True, "max_seq_length": 512}
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if any(state.get(key) != value for key, value in expected.items()):
            raise ValueError(f"Stale {strategy} embedding cache; remove it before rerunning")
        vectors = np.load(vector_path, mmap_mode="r+")
        if vectors.shape != (len(rows), dimension):
            raise ValueError("Embedding cache shape mismatch")
        start = state["completed"]
    else:
        vectors = np.lib.format.open_memmap(vector_path, mode="w+", dtype=np.float32,
                                            shape=(len(rows), dimension))
        start = 0
        state = dict(expected, completed=0)
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(f"{strategy}: {start}/{len(rows)} passages already embedded", flush=True)
    started = time.perf_counter()
    for offset in range(start, len(rows), batch_size):
        batch = rows[offset:offset + batch_size]
        encoded = model.encode([passage_input(row) for row in batch],
                               batch_size=batch_size, normalize_embeddings=True,
                               convert_to_numpy=True, show_progress_bar=False)
        vectors[offset:offset + len(batch)] = encoded.astype(np.float32)
        vectors.flush()
        state["completed"] = offset + len(batch)
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        if state["completed"] % (batch_size * 20) < batch_size or state["completed"] == len(rows):
            print(f"{strategy}: {state['completed']}/{len(rows)}", flush=True)
    elapsed = time.perf_counter() - started
    if start == 0:
        state["initial_encoding_seconds"] = round(elapsed, 3)
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return vectors, elapsed, fingerprint, state.get("initial_encoding_seconds")


def evaluate(model, vectors, passages, tuning, gold_field, strategy, batch_size):
    ids = [row["passage_id"] for row in passages]
    page_ids = [row["page_id"] for row in passages]
    position = {passage_id: i for i, passage_id in enumerate(ids)}
    query_vectors = model.encode([QUERY_PREFIX + row["question"] for row in tuning],
                                 batch_size=batch_size, normalize_embeddings=True,
                                 convert_to_numpy=True, show_progress_bar=False)
    predictions = []
    ranks = []
    search_started = time.perf_counter()
    for question, query_vector in zip(tuning, query_vectors):
        gold_id = question[gold_field]
        if gold_id and gold_id not in position:
            raise ValueError(f"Unknown gold ID {gold_id}")
        if (question["target_answerable"] == "true") != bool(gold_id):
            raise ValueError(f"Answerability/gold mismatch for {question['question_id']}")
        scores = vectors @ query_vector.astype(np.float32)
        order = np.argsort(-scores, kind="stable")
        top = order[:5]
        rank = int(np.flatnonzero(order == position[gold_id])[0]) + 1 if gold_id else None
        if gold_id:
            ranks.append(rank)
        predictions.append({
            "strategy": strategy, "question_id": question["question_id"],
            "answerable": question["target_answerable"], "gold_passage_id": gold_id,
            "gold_rank": rank or "", "top1_passage_id": ids[top[0]],
            "top1_page_id": page_ids[top[0]],
            "top3_passage_ids": " ".join(ids[i] for i in top[:3]),
            "top5_passage_ids": " ".join(ids[i] for i in top),
            "top1_cosine": float(scores[top[0]]),
        })
        print(f"  {question['question_id']}: gold rank {rank if gold_id else 'n/a'}", flush=True)
    seconds = time.perf_counter() - search_started
    metrics = {"retriever": "multilingual_e5_small", "strategy": strategy,
               "corpus_passages": len(passages), "tuning_questions": len(tuning),
               "answerable_scored": len(ranks),
               "unanswerable_unscored": len(tuning) - len(ranks),
               "recall_at_1": sum(rank <= 1 for rank in ranks) / len(ranks),
               "recall_at_3": sum(rank <= 3 for rank in ranks) / len(ranks),
               "recall_at_5": sum(rank <= 5 for rank in ranks) / len(ranks),
               "mrr": sum(1 / rank for rank in ranks) / len(ranks)}
    return metrics, predictions, seconds


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    all_questions = read_csv(DATA / "retrieval_question_worksheet.csv")
    tuning = [row for row in all_questions if row["split"] == "retrieval_tune"]
    if len(all_questions) != 60 or len(tuning) != 30 or sum(
        row["target_answerable"] == "true" for row in tuning
    ) != 25:
        raise ValueError("Expected the frozen 30-question tuning set with 25 answerable")
    model, device = load_model()
    batch_size = 64 if device == "cuda" else 16
    metrics = []
    predictions = []
    timings = {}
    fingerprints = {}
    for strategy, suffix, gold_field in (
        ("fixed_overlap", "fixed", "gold_fixed_passage_id"),
        ("section_aware", "section", "gold_section_passage_id"),
    ):
        path = DATA / f"passages_{suffix}.csv"
        passages = read_csv(path)
        vectors, encoding_seconds, fingerprint, initial_encoding_seconds = encode_corpus(
            model, passages, path, batch_size, suffix
        )
        result, rows, search_seconds = evaluate(
            model, vectors, passages, tuning, gold_field, strategy, batch_size
        )
        metrics.append(result)
        predictions.extend(rows)
        timings[strategy] = {"encoding_this_run_seconds": round(encoding_seconds, 3),
                             "initial_encoding_seconds": initial_encoding_seconds,
                             "search_30_questions_seconds": round(search_seconds, 3)}
        fingerprints[strategy] = fingerprint
        write_csv(RESULTS / "dense_tuning_metrics.csv", metrics)
        write_csv(RESULTS / "dense_tuning_predictions.csv", predictions)
    bm25 = {row["strategy"]: row for row in read_csv(RESULTS / "bm25_tuning_metrics.csv")}
    comparison = []
    for result in metrics:
        baseline = bm25[result["strategy"]]
        if (int(baseline["corpus_passages"]) != result["corpus_passages"] or
                int(baseline["answerable_scored"]) != result["answerable_scored"]):
            raise ValueError("BM25 baseline corpus or scored-question count differs")
        comparison.append({"retriever": "bm25", **baseline})
        comparison.append(result)
    write_csv(RESULTS / "retrieval_tuning_comparison.csv", comparison)
    run = {"created_utc": datetime.now(timezone.utc).isoformat(),
           "model_id": MODEL_ID, "model_revision": MODEL_REVISION,
           "device": device, "batch_size": batch_size,
           "query_prefix": QUERY_PREFIX, "passage_prefix": PASSAGE_PREFIX,
           "passage_format": "passage: {year} {model} {section} {text}",
           "max_seq_length": 512, "pooling": "model SentenceTransformer configuration",
           "normalized_embeddings": True, "similarity": "cosine via normalized dot product",
           "scored_split": "retrieval_tune", "final_split_used": False,
           "metric_denominator": "25 answerable tuning questions",
           "gold_match": "exact passage ID", "corpus_sha256": fingerprints,
           "timings": timings}
    (RESULTS / "dense_tuning_run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    for row in metrics:
        print(row)


if __name__ == "__main__":
    main()
