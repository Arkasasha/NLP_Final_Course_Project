"""Make a reproducible document-grouped intent-classifier split.

Run after reviewing data/questions.csv. This script preserves all question rows
and writes the classifier split as a separate column.
"""

import csv
import difflib
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
SEED = 42
SPLITS = ("train", "validation", "test")
FRACTIONS = (0.70, 0.15, 0.15)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def choose_assignment(groups, intents):
    total = sum(len(rows) for rows in groups.values())
    totals = Counter(row["intent"] for rows in groups.values() for row in rows)
    rng = random.Random(SEED)
    sources = sorted(groups, key=int)
    best = None
    best_score = float("inf")
    # Randomized document orders and a size/category objective avoid an unlucky
    # manual order while keeping the result fixed by SEED.
    split_source_counts = (39, 8, len(sources) - 47)
    for _ in range(20000):
        order = sources[:]
        rng.shuffle(order)
        sizes = Counter()
        counts = {split: Counter() for split in SPLITS}
        assignment = {source: split for split, n, start in
                      zip(SPLITS, split_source_counts,
                          (0, split_source_counts[0], sum(split_source_counts[:2])))
                      for source in order[start:start + n]}
        for source, split in assignment.items():
            sizes[split] += len(groups[source])
            counts[split].update(row["intent"] for row in groups[source])
        score = sum(((sizes[split] - total * fraction) / (total * fraction)) ** 2
                    for split, fraction in zip(SPLITS, FRACTIONS))
        score += sum(
            ((counts[split][intent] - totals[intent] * fraction)
             / max(totals[intent] * fraction, 1)) ** 2
            for split, fraction in zip(SPLITS, FRACTIONS) for intent in intents
        ) / len(intents)
        if all(counts[split][intent] for split in SPLITS for intent in intents) and score < best_score:
            best, best_score = assignment, score
    if best is None:
        raise ValueError("Could not cover every intent in every split")
    return best


def near_duplicates(rows):
    pairs = []
    for i, left in enumerate(rows):
        for right in rows[i + 1:]:
            if left["classifier_split"] == right["classifier_split"]:
                continue
            if left["intent"] != right["intent"]:
                continue
            a, b = left["question"].casefold(), right["question"].casefold()
            score = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
            if score >= 0.85:
                pairs.append({"question_id_1": left["question_id"],
                              "split_1": left["classifier_split"],
                              "question_1": left["question"],
                              "question_id_2": right["question_id"],
                              "split_2": right["classifier_split"],
                              "question_2": right["question"],
                              "intent": left["intent"], "similarity": f"{score:.3f}"})
    return sorted(pairs, key=lambda row: -float(row["similarity"]))


def main():
    questions = read(DATA / "questions.csv")
    if len(questions) < 250:
        raise ValueError("Expected at least 250 questions")
    groups = defaultdict(list)
    for row in questions:
        groups[row["source_id"]].append(row)
    intents = sorted({row["intent"] for row in questions})
    assignment = choose_assignment(groups, intents)
    output = [dict(row, classifier_split=assignment[row["source_id"]]) for row in questions]
    write(DATA / "classifier_questions.csv", list(questions[0]) + ["classifier_split"], output)
    counts = Counter((row["classifier_split"], row["intent"]) for row in output)
    counts_rows = [{"classifier_split": split, "intent": intent,
                    "question_count": counts[split, intent],
                    "source_count": len({row["source_id"] for row in output
                                         if row["classifier_split"] == split and row["intent"] == intent})}
                   for split in SPLITS for intent in intents]
    write(RESULTS / "classifier_category_counts.csv",
          ["classifier_split", "intent", "question_count", "source_count"], counts_rows)
    duplicates = near_duplicates(output)
    write(RESULTS / "classifier_cross_split_near_duplicates.csv",
          ["question_id_1", "split_1", "question_1", "question_id_2", "split_2",
           "question_2", "intent", "similarity"], duplicates)
    for split in SPLITS:
        print(split, sum(row["classifier_split"] == split for row in output),
              "questions;", sum(value == split for value in assignment.values()), "manuals")
    print(len(duplicates), "same-intent cross-split pairs with character similarity >= 0.85")


if __name__ == "__main__":
    main()
