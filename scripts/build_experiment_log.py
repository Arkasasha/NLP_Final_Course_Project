"""Consolidate completed experiment artifacts and categorize observed failures.

This script reads saved results. It does not retrain models or use the reserved
retrieval_final questions.
"""

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DATA = ROOT / "data"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(path, rows, fields=None):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def log_row(task, method, strategy, split, seed, settings, metrics,
            runtime, runtime_scope, source):
    return {"experiment_id": f"{task}:{method}:{strategy or 'none'}:{split}:{seed or 'none'}",
            "task": task, "method": method, "strategy": strategy, "split": split,
            "seed": seed, "settings_json": json.dumps(settings, sort_keys=True),
            "metrics_json": json.dumps(metrics, sort_keys=True),
            "runtime_seconds": runtime, "runtime_scope": runtime_scope,
            "source_artifact": source}


def build_log():
    rows = []
    bm_run = read_json(RESULTS / "bm25_tuning_run.json")
    for metric in read_csv(RESULTS / "bm25_tuning_metrics.csv"):
        strategy = metric["strategy"]
        timing = bm_run["timings"][strategy]
        rows.append(log_row(
            "retrieval", "BM25", strategy, "retrieval_tune", "",
            {"tokenizer": "porter unicode61", "query": bm_run["query"],
             "column_weights": bm_run["column_weights"], "corpus_passages": int(metric["corpus_passages"])},
            {key: float(metric[key]) for key in ("recall_at_1", "recall_at_3", "recall_at_5", "mrr")},
            round(timing["index_seconds"] + timing["search_30_questions_seconds"], 3),
            "index build plus 30-query search", "results/bm25_tuning_run.json"))
    dense_run = read_json(RESULTS / "dense_tuning_run.json")
    for metric in read_csv(RESULTS / "dense_tuning_metrics.csv"):
        strategy = metric["strategy"]
        timing = dense_run["timings"][strategy]
        rows.append(log_row(
            "retrieval", "multilingual_E5_small", strategy, "retrieval_tune", "",
            {"model_id": dense_run["model_id"], "model_revision": dense_run["model_revision"],
             "device": dense_run["device"], "query_prefix": dense_run["query_prefix"],
             "passage_prefix": dense_run["passage_prefix"],
             "max_seq_length": dense_run["max_seq_length"],
             "corpus_passages": int(metric["corpus_passages"]),
             "cached_search_seconds": timing["search_30_questions_seconds"]},
            {key: float(metric[key]) for key in ("recall_at_1", "recall_at_3", "recall_at_5", "mrr")},
            timing["initial_encoding_seconds"],
            "initial full-corpus embedding only; cached rerun search time is in settings_json",
            "results/dense_tuning_run.json"))
    preprocessing = read_csv(RESULTS / "preprocessing_comparison.csv")
    for choice in ("keep_stopwords", "remove_stopwords"):
        first = next(row for row in preprocessing if row["preprocessing"] == choice)
        rows.append(log_row(
            "preprocessing", "multinomial_naive_bayes", choice, "validation", "",
            {"features": first["features"], "alpha": float(first["alpha"]),
             "train_questions": int(first["train_questions"]),
             "validation_questions": int(first["validation_questions"])},
            {"accuracy": float(first["accuracy"]), "macro_f1": float(first["macro_f1"])},
            float(first["runtime_seconds"]), "fit plus validation prediction",
            "results/preprocessing_comparison.csv"))
    retrieval_preprocessing_path = RESULTS / "retrieval_preprocessing_run.json"
    if retrieval_preprocessing_path.exists():
        retrieval_preprocessing = read_json(retrieval_preprocessing_path)
        for metric in read_csv(RESULTS / "retrieval_preprocessing_comparison.csv"):
            choice = metric["preprocessing"]
            rows.append(log_row(
                "retrieval_preprocessing_post_final", "BM25", choice, "retrieval_tune", "",
                {**retrieval_preprocessing["controlled_settings"],
                 "changed_choice": retrieval_preprocessing["changed_choice"],
                 "post_final_diagnostic": True},
                {key: float(metric[key]) for key in ("recall_at_1", "recall_at_3", "recall_at_5", "mrr")},
                float(metric["search_seconds"]), "30-query search; index already built",
                "results/retrieval_preprocessing_run.json"))
    refusal = read_json(RESULTS / "refusal_tuning_run.json")
    rows.append(log_row(
        "refusal", "BM25", "section_aware", "retrieval_tune", "",
        {"score": refusal["score"], "threshold": refusal["threshold"],
         "selection": refusal["selection"], "corpus_passages": refusal["corpus_passages"]},
        {key: refusal["selected_counts"][key] for key in (
            "answered_total", "refused_total", "answerable_answered",
            "answerable_wrongly_refused", "unanswerable_correctly_refused",
            "unanswerable_wrongly_answered", "balanced_accuracy")},
        refusal["runtime_seconds"], "index, score 30 questions, and threshold sweep",
        "results/refusal_tuning_run.json"))
    classifier_run = read_json(RESULTS / "intent_classifier_run.json")
    for method, short in (("tfidf_logistic_regression", "tfidf"),
                          ("bert_mini_finetuned", "transformer")):
        for split in ("validation", "test"):
            for metric in read_csv(RESULTS / f"intent_{short}_{split}_metrics.csv"):
                settings = classifier_run["tfidf" if short == "tfidf" else "transformer"]
                rows.append(log_row(
                    "intent_classification", method, "source_grouped", split,
                    int(metric["seed"]), settings,
                    {key: float(metric[key]) for key in ("accuracy", "macro_f1", "weighted_f1")},
                    float(metric["runtime_seconds"]),
                    "fit plus validation scoring" if split == "validation"
                    else "saved-checkpoint load plus test inference",
                    f"results/intent_{short}_{split}_metrics.csv"))
    write_csv(RESULTS / "experiment_log.csv", rows)
    return rows


def failure_row(task, method, strategy, split, seed, question_id, category,
                gold, observed, detail):
    return {"task": task, "method": method, "strategy": strategy, "split": split,
            "seed": seed, "question_id": question_id, "category": category,
            "gold": gold, "observed": observed, "detail": detail}


def build_failures():
    rows = []
    tuning = {row["question_id"]: row for row in read_csv(
        DATA / "retrieval_question_worksheet.csv") if row["split"] == "retrieval_tune"}
    for method, path in (("BM25", "bm25_tuning_predictions.csv"),
                         ("multilingual_E5_small", "dense_tuning_predictions.csv")):
        for prediction in read_csv(RESULTS / path):
            question = tuning[prediction["question_id"]]
            if question["target_answerable"] != "true":
                continue
            gold = prediction["gold_passage_id"]
            rank = int(prediction["gold_rank"]) if prediction["gold_rank"] else None
            if rank == 1:
                continue
            top = prediction["top1_passage_id"]
            gold_page = question["gold_page_id"]
            if top and prediction["top1_page_id"] == gold_page:
                category = "same_page_wrong_passage_at_1"
            elif rank is not None and rank <= 5:
                category = "gold_at_rank_2_to_5"
            elif top and top.split("-")[0] == gold.split("-")[0]:
                category = "gold_beyond_5_same_source_at_1"
            else:
                category = "gold_beyond_5_wrong_source_at_1"
            rows.append(failure_row(
                "retrieval", method, prediction["strategy"], "retrieval_tune", "",
                prediction["question_id"], category, gold, top,
                f"gold_rank={rank if rank is not None else 'not_found'}; top1_page={prediction['top1_page_id']}"))
    for prediction in read_csv(RESULTS / "refusal_tuning_questions.csv"):
        if prediction["decision_correct"] == "True":
            continue
        category = ("false_refusal" if prediction["answerable"] == "true"
                    else "missed_refusal")
        rows.append(failure_row(
            "refusal", "BM25", "section_aware", "retrieval_tune", "",
            prediction["question_id"], category, prediction["answerable"],
            prediction["decision"], f"evidence_score={prediction['evidence_score']}"))
    for method, short in (("tfidf_logistic_regression", "tfidf"),
                          ("bert_mini_finetuned", "transformer")):
        for split in ("validation", "test"):
            for prediction in read_csv(RESULTS / f"intent_{short}_{split}_predictions.csv"):
                if prediction["gold_intent"] == prediction["predicted_intent"]:
                    continue
                rows.append(failure_row(
                    "intent_classification", method, "source_grouped", split,
                    int(prediction["seed"]), prediction["question_id"],
                    "intent_confusion", prediction["gold_intent"],
                    prediction["predicted_intent"],
                    f"source_id={prediction['source_id']}"))
    write_csv(RESULTS / "failure_catalog.csv", rows)
    counts = Counter((row["task"], row["method"], row["strategy"], row["split"],
                      row["category"]) for row in rows)
    summary = [{"task": task, "method": method, "strategy": strategy,
                "split": split, "category": category, "count": count}
               for (task, method, strategy, split, category), count in sorted(counts.items())]
    write_csv(RESULTS / "failure_summary.csv", summary)
    confusion_groups = {}
    for row in rows:
        if row["task"] != "intent_classification":
            continue
        key = (row["method"], row["split"], row["gold"], row["observed"])
        confusion_groups.setdefault(key, []).append(row["question_id"])
    confusions = [{"method": method, "split": split, "actual_intent": actual,
                   "predicted_intent": predicted, "error_predictions": len(ids),
                   "distinct_question_ids": len(set(ids)),
                   "question_ids": " ".join(sorted(set(ids)))}
                  for (method, split, actual, predicted), ids in confusion_groups.items()]
    confusions.sort(key=lambda row: (row["method"], row["split"],
                                     -row["error_predictions"], row["actual_intent"]))
    write_csv(RESULTS / "classifier_confusion_summary.csv", confusions)
    return rows, summary


def main():
    log = build_log()
    failures, summary = build_failures()
    print(f"Logged {len(log)} experiment rows and {len(failures)} failure rows")
    for row in summary:
        if row["split"] in ("retrieval_tune", "test"):
            print(row)


if __name__ == "__main__":
    main()
