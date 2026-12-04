"""Compare English stopword choices on the document-held-out validation split.

Only preprocessing changes. Both runs use lowercase word unigrams and the same
multinomial Naive Bayes model with Laplace smoothing alpha=1. The test split is
not used for training, fitting, scoring, or model selection.
"""

import csv
import math
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "classifier_questions.csv"
OUTPUT = ROOT / "results" / "preprocessing_comparison.csv"
STOPWORDS = set("""
a an and are as at be been but by can could did do does for from had has have
how i if in into is it its may might my of on or our should that the their
them there these this those to was were what when where which who why will with
would you your
""".split())
TOKEN = re.compile(r"[a-z]+(?:'[a-z]+)?|\d+(?:\.\d+)?")


def tokenize(text, remove_stopwords):
    words = TOKEN.findall(text.casefold())
    return [word for word in words if word not in STOPWORDS] if remove_stopwords else words


def fit(rows, remove_stopwords):
    labels = sorted({row["intent"] for row in rows})
    class_docs = Counter()
    class_terms = defaultdict(Counter)
    vocabulary = set()
    for row in rows:
        label = row["intent"]
        terms = tokenize(row["question"], remove_stopwords)
        class_docs[label] += 1
        class_terms[label].update(terms)
        vocabulary.update(terms)
    return labels, class_docs, class_terms, vocabulary


def predict(question, model, remove_stopwords):
    labels, class_docs, class_terms, vocabulary = model
    terms = Counter(word for word in tokenize(question, remove_stopwords) if word in vocabulary)
    total_docs = sum(class_docs.values())
    scores = {}
    for label in labels:
        term_total = sum(class_terms[label].values())
        denominator = term_total + len(vocabulary)
        scores[label] = math.log(class_docs[label] / total_docs) + sum(
            count * math.log((class_terms[label][term] + 1) / denominator)
            for term, count in terms.items()
        )
    return max(labels, key=lambda label: (scores[label], label))


def metrics(gold, predicted, labels):
    accuracy = sum(a == b for a, b in zip(gold, predicted)) / len(gold)
    f1s = []
    for label in labels:
        tp = sum(a == label and b == label for a, b in zip(gold, predicted))
        fp = sum(a != label and b == label for a, b in zip(gold, predicted))
        fn = sum(a == label and b != label for a, b in zip(gold, predicted))
        f1s.append(2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0)
    return accuracy, sum(f1s) / len(f1s), dict(zip(labels, f1s))


def main():
    with INPUT.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    train = [row for row in rows if row["classifier_split"] == "train"]
    validation = [row for row in rows if row["classifier_split"] == "validation"]
    assert len(train) == 177 and len(validation) == 38
    assert not {r["source_id"] for r in train} & {r["source_id"] for r in validation}
    labels = sorted({row["intent"] for row in train})
    gold = [row["intent"] for row in validation]
    result_rows = []
    for name, remove in (("keep_stopwords", False), ("remove_stopwords", True)):
        started = time.perf_counter()
        model = fit(train, remove)
        predictions = [predict(row["question"], model, remove) for row in validation]
        accuracy, macro_f1, per_class = metrics(gold, predictions, labels)
        runtime = time.perf_counter() - started
        for label in labels:
            result_rows.append({"preprocessing": name, "model": "multinomial_naive_bayes",
                                "alpha": 1, "features": "lowercase_word_unigrams",
                                "train_questions": len(train), "validation_questions": len(validation),
                                "intent": label, "intent_f1": f"{per_class[label]:.4f}",
                                "accuracy": f"{accuracy:.4f}", "macro_f1": f"{macro_f1:.4f}",
                                "runtime_seconds": f"{runtime:.6f}"})
        print(f"{name}: accuracy={accuracy:.4f}, macro_F1={macro_f1:.4f}")
    with OUTPUT.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(result_rows[0]))
        writer.writeheader()
        writer.writerows(result_rows)


if __name__ == "__main__":
    main()
