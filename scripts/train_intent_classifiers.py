"""Train and compare intent classifiers on the 250-question document split.

Run with --model tfidf first, then --model transformer (which downloads a small
pretrained model on first use). Both use the same fixed train/validation rows.
The held-out test rows are checked for leakage but are never scored here.
"""

import argparse
import csv
import json
import random
import time
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "classifier_questions.csv"
RESULTS = ROOT / "results"
MODELS = ROOT / "models"
SEEDS = (13, 42, 87)
MODEL_ID = "google/bert_uncased_L-2_H-128_A-2"
MODEL_REVISION = "30b0a37ccaaa32f332884b96992754e246e48c5f"
MAX_LENGTH = 96
EPOCHS = 20
BATCH_SIZE = 16
LEARNING_RATE = 3e-4
STOPWORDS = set("""
a an and are as at be been but by can could did do does for from had has have
how i if in into is it its may might my of on or our should that the their
them there these this those to was were what when where which who why will with
would you your
""".split())


def load_data():
    with INPUT.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 250 or len({row["question_id"] for row in rows}) != 250:
        raise ValueError("Expected 250 unique question IDs")
    groups = {split: [row for row in rows if row["classifier_split"] == split]
              for split in ("train", "validation", "test")}
    if [len(groups[x]) for x in groups] != [177, 38, 35]:
        raise ValueError("Classifier split counts changed")
    source_sets = [{row["source_id"] for row in part} for part in groups.values()]
    if any(source_sets[i] & source_sets[j] for i in range(3) for j in range(i + 1, 3)):
        raise ValueError("Source document leakage between classifier splits")
    labels = sorted({row["intent"] for row in groups["train"]})
    if len(labels) != 7 or any(row["intent"] not in labels for row in rows):
        raise ValueError("Expected seven intent categories")
    return groups["train"], groups["validation"], groups["test"], labels


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def metric_row(model, seed, gold, predictions, labels, seconds, split="validation"):
    result = {"model": model, "seed": seed, "split": split,
              "train_questions": 177, "evaluation_questions": len(gold),
              "accuracy": accuracy_score(gold, predictions),
              "macro_f1": f1_score(gold, predictions, labels=labels, average="macro", zero_division=0),
              "weighted_f1": f1_score(gold, predictions, labels=labels, average="weighted", zero_division=0),
              "runtime_seconds": round(seconds, 3)}
    result.update({f"f1_{label}": f1_score(gold, predictions, labels=[label],
                                           average="macro", zero_division=0)
                   for label in labels})
    return result


def prediction_rows(model, seed, evaluation, predictions, split="validation"):
    return [{"model": model, "seed": seed, "split": split,
             "question_id": row["question_id"], "source_id": row["source_id"],
             "gold_intent": row["intent"], "predicted_intent": prediction,
             "correct": row["intent"] == prediction}
            for row, prediction in zip(evaluation, predictions)]


def train_tfidf(train, validation, labels):
    import joblib

    train_text = [row["question"] for row in train]
    validation_text = [row["question"] for row in validation]
    train_labels = [row["intent"] for row in train]
    gold = [row["intent"] for row in validation]
    metrics, predictions = [], []
    for seed in SEEDS:
        started = time.perf_counter()
        vectorizer = TfidfVectorizer(lowercase=True, stop_words=sorted(STOPWORDS),
                                     ngram_range=(1, 2), sublinear_tf=True)
        x_train = vectorizer.fit_transform(train_text)
        x_validation = vectorizer.transform(validation_text)
        classifier = LogisticRegression(solver="saga", C=1.0, max_iter=5000,
                                        tol=1e-4, random_state=seed)
        classifier.fit(x_train, train_labels)
        predicted = classifier.predict(x_validation).tolist()
        seconds = time.perf_counter() - started
        joblib.dump({"vectorizer": vectorizer, "classifier": classifier,
                     "labels": labels, "seed": seed}, MODELS / f"intent_tfidf_seed_{seed}.joblib")
        metrics.append(metric_row("tfidf_logistic_regression", seed, gold, predicted, labels, seconds))
        predictions.extend(prediction_rows("tfidf_logistic_regression", seed, validation, predicted))
        print(f"TF-IDF seed {seed}: accuracy={metrics[-1]['accuracy']:.3f}, "
              f"macro_F1={metrics[-1]['macro_f1']:.3f}", flush=True)
    write_csv(RESULTS / "intent_tfidf_validation_metrics.csv", metrics)
    write_csv(RESULTS / "intent_tfidf_validation_predictions.csv", predictions)


def train_transformer(train, validation, labels):
    import torch
    from torch.utils.data import DataLoader, TensorDataset
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cpu":
        torch.set_num_threads(min(8, torch.get_num_threads()))
    cache_dir = MODELS / "hf"
    snapshot = cache_dir / "models--google--bert_uncased_L-2_H-128_A-2" / "snapshots" / MODEL_REVISION
    offline = snapshot.exists()
    label_to_id = {label: i for i, label in enumerate(labels)}
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION,
                                              cache_dir=cache_dir, local_files_only=offline)
    train_tokens = tokenizer([row["question"] for row in train], padding="max_length",
                             truncation=True, max_length=MAX_LENGTH, return_tensors="pt")
    validation_tokens = tokenizer([row["question"] for row in validation],
                                  padding="max_length", truncation=True,
                                  max_length=MAX_LENGTH, return_tensors="pt")
    train_targets = torch.tensor([label_to_id[row["intent"]] for row in train])
    dataset = TensorDataset(train_tokens["input_ids"], train_tokens["attention_mask"],
                            train_targets)
    gold = [row["intent"] for row in validation]
    metrics, predictions = [], []
    for seed in SEEDS:
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        if device.type == "cuda":
            torch.cuda.manual_seed_all(seed)
        generator = torch.Generator().manual_seed(seed)
        loader = DataLoader(dataset, batch_size=BATCH_SIZE, shuffle=True, generator=generator)
        started = time.perf_counter()
        model = AutoModelForSequenceClassification.from_pretrained(
            MODEL_ID, revision=MODEL_REVISION, cache_dir=cache_dir,
            local_files_only=offline, num_labels=len(labels),
            use_kernels=False,
            id2label={i: label for label, i in label_to_id.items()},
            label2id=label_to_id,
        ).to(device)
        optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE,
                                      weight_decay=0.01)
        for epoch in range(EPOCHS):
            model.train()
            total_loss = 0.0
            for input_ids, attention_mask, targets in loader:
                optimizer.zero_grad(set_to_none=True)
                output = model(input_ids=input_ids.to(device),
                               attention_mask=attention_mask.to(device),
                               labels=targets.to(device))
                output.loss.backward()
                optimizer.step()
                total_loss += output.loss.item()
            print(f"Transformer seed {seed}, epoch {epoch + 1}/{EPOCHS}: "
                  f"train loss={total_loss / len(loader):.4f}", flush=True)
        model.eval()
        with torch.no_grad():
            logits = model(input_ids=validation_tokens["input_ids"].to(device),
                           attention_mask=validation_tokens["attention_mask"].to(device)).logits
        predicted = [labels[i] for i in logits.argmax(dim=1).cpu().tolist()]
        seconds = time.perf_counter() - started
        destination = MODELS / f"intent_bert_seed_{seed}"
        model.save_pretrained(destination)
        tokenizer.save_pretrained(destination)
        metrics.append(metric_row("bert_mini_finetuned", seed, gold, predicted, labels, seconds))
        predictions.extend(prediction_rows("bert_mini_finetuned", seed, validation, predicted))
        write_csv(RESULTS / "intent_transformer_validation_metrics.csv", metrics)
        write_csv(RESULTS / "intent_transformer_validation_predictions.csv", predictions)
        print(f"Transformer seed {seed}: accuracy={metrics[-1]['accuracy']:.3f}, "
              f"macro_F1={metrics[-1]['macro_f1']:.3f}", flush=True)


def summarize():
    with (RESULTS / "intent_tfidf_validation_metrics.csv").open(encoding="utf-8") as stream:
        tfidf = list(csv.DictReader(stream))
    with (RESULTS / "intent_transformer_validation_metrics.csv").open(encoding="utf-8") as stream:
        transformer = list(csv.DictReader(stream))
    if len(tfidf) != len(transformer) or len(tfidf) != len(SEEDS):
        raise ValueError("Need three completed seeds for both models")
    combined = tfidf + transformer
    write_csv(RESULTS / "intent_classifier_validation_runs.csv", combined)
    summary = []
    for name, rows in (("tfidf_logistic_regression", tfidf),
                       ("bert_mini_finetuned", transformer)):
        for metric in ("accuracy", "macro_f1", "weighted_f1"):
            values = np.array([float(row[metric]) for row in rows])
            summary.append({"model": name, "metric": metric, "seeds": "13 42 87",
                            "mean": float(values.mean()), "std_population": float(values.std()),
                            "min": float(values.min()), "max": float(values.max())})
    write_csv(RESULTS / "intent_classifier_validation_summary.csv", summary)
    run_path = RESULTS / "intent_classifier_run.json"
    previous = json.loads(run_path.read_text(encoding="utf-8")) if run_path.exists() else {}
    run = {"dataset": str(INPUT.relative_to(ROOT)), "total_questions": 250,
           "train_questions": 177, "validation_questions": 38, "held_out_test_questions": 35,
           "test_used": previous.get("test_used", False),
           "source_grouped": True, "seeds": list(SEEDS),
           "tfidf": {"stopwords": sorted(STOPWORDS), "ngrams": [1, 2],
                     "sublinear_tf": True, "classifier": "LogisticRegression",
                     "solver": "saga", "C": 1.0, "max_iter": 5000},
           "transformer": {"model_id": MODEL_ID, "model_revision": MODEL_REVISION,
                           "max_length": MAX_LENGTH,
                           "epochs": EPOCHS, "batch_size": BATCH_SIZE,
                           "learning_rate": LEARNING_RATE,
                           "optimizer": "AdamW", "weight_decay": 0.01},
           "primary_metric": "macro_f1"}
    if previous.get("test_evaluation"):
        run["test_evaluation"] = previous["test_evaluation"]
    run_path.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    for row in summary:
        print(row)


def evaluate_test(test, labels):
    """Use frozen seed checkpoints once; no fitting or hyperparameter changes."""
    import joblib
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    gold = [row["intent"] for row in test]
    texts = [row["question"] for row in test]
    tfidf_metrics, tfidf_predictions = [], []
    transformer_metrics, transformer_predictions = [], []
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    for seed in SEEDS:
        started = time.perf_counter()
        saved = joblib.load(MODELS / f"intent_tfidf_seed_{seed}.joblib")
        predicted = saved["classifier"].predict(saved["vectorizer"].transform(texts)).tolist()
        tfidf_metrics.append(metric_row("tfidf_logistic_regression", seed, gold, predicted,
                                        labels, time.perf_counter() - started, split="test"))
        tfidf_predictions.extend(prediction_rows("tfidf_logistic_regression", seed,
                                                 test, predicted, split="test"))
        started = time.perf_counter()
        directory = MODELS / f"intent_bert_seed_{seed}"
        tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True)
        model = AutoModelForSequenceClassification.from_pretrained(
            directory, local_files_only=True, use_kernels=False
        ).to(device)
        model.eval()
        tokens = tokenizer(texts, padding="max_length", truncation=True,
                           max_length=MAX_LENGTH, return_tensors="pt")
        with torch.no_grad():
            logits = model(input_ids=tokens["input_ids"].to(device),
                           attention_mask=tokens["attention_mask"].to(device)).logits
        predicted = [labels[index] for index in logits.argmax(dim=1).cpu().tolist()]
        transformer_metrics.append(metric_row("bert_mini_finetuned", seed, gold, predicted,
                                              labels, time.perf_counter() - started,
                                              split="test"))
        transformer_predictions.extend(prediction_rows("bert_mini_finetuned", seed,
                                                       test, predicted, split="test"))
        print(f"Test seed {seed}: TF-IDF macro_F1={tfidf_metrics[-1]['macro_f1']:.3f}; "
              f"BERT mini macro_F1={transformer_metrics[-1]['macro_f1']:.3f}", flush=True)
    write_csv(RESULTS / "intent_tfidf_test_metrics.csv", tfidf_metrics)
    write_csv(RESULTS / "intent_tfidf_test_predictions.csv", tfidf_predictions)
    write_csv(RESULTS / "intent_transformer_test_metrics.csv", transformer_metrics)
    write_csv(RESULTS / "intent_transformer_test_predictions.csv", transformer_predictions)
    summary = []
    for model_name, rows in (("tfidf_logistic_regression", tfidf_metrics),
                             ("bert_mini_finetuned", transformer_metrics)):
        for metric in ("accuracy", "macro_f1", "weighted_f1"):
            values = np.array([row[metric] for row in rows])
            summary.append({"model": model_name, "metric": metric, "seeds": "13 42 87",
                            "mean": float(values.mean()), "std_population": float(values.std()),
                            "min": float(values.min()), "max": float(values.max())})
    write_csv(RESULTS / "intent_classifier_test_summary.csv", summary)
    run_path = RESULTS / "intent_classifier_run.json"
    run = json.loads(run_path.read_text(encoding="utf-8"))
    run["test_used"] = True
    run["test_evaluation"] = "single evaluation of frozen six seed checkpoints"
    run_path.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("tfidf", "transformer", "summary", "test", "both"),
                        default="both")
    args = parser.parse_args()
    train, validation, test, labels = load_data()
    MODELS.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    if args.model in ("tfidf", "both"):
        train_tfidf(train, validation, labels)
    if args.model in ("transformer", "both"):
        train_transformer(train, validation, labels)
    if args.model in ("summary", "both"):
        summarize()
    if args.model == "test":
        evaluate_test(test, labels)


if __name__ == "__main__":
    main()
