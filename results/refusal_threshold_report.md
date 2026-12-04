# Retrieval refusal threshold (tuning set only)

## Decision rule

Use the strongest tuned retriever, SQLite FTS5 BM25 over the **section-aware** passage corpus (51,542 passages). For a question, retrieve the highest-ranked passage and define its evidence score as `-bm25(top passage)`; a larger value is a stronger keyword match. **Answer when score ≥ threshold; otherwise refuse.** This score estimates whether a matching passage was found. It does not verify that a generated answer is correct.

The threshold was selected using only the 30 `retrieval_tune` questions: 25 answerable and five unanswerable. The 30 reserved `retrieval_final` questions were neither scored nor used to choose the cutoff. Because the classes are imbalanced, selection maximizes balanced answerability accuracy: `(answerable answer rate + unanswerable refusal rate) / 2`. Ties favor fewer wrongly refused answerable questions.

| Threshold | Answered | Refused | Answerable answered | Answerable wrongly refused | Unanswerable correctly refused | Unanswerable wrongly answered | Balanced accuracy |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 16.289 | 30 | 0 | 25 | 0 | 0 | 5 | 0.50 |
| 20.311 | 27 | 3 | 24 | 1 | 2 | 3 | 0.68 |
| 20.987 | 25 | 5 | 23 | 2 | 3 | 2 | 0.76 |
| **21.307** | **24** | **6** | **23** | **2** | **4** | **1** | **0.86** |
| 21.934 | 22 | 8 | 21 | 4 | 4 | 1 | 0.82 |
| 27.557 | 10 | 20 | 10 | 15 | 5 | 0 | 0.70 |

At the chosen cutoff, refusal precision is 4/6 = **0.667** and refusal recall is 4/5 = **0.800**. The two false refusals are `RQ003` and `RQ016`. The missed refusal is `RQ019`, which asks for the **current measured cargo weight of a personal vehicle**. Static manuals mention cargo weight, so keyword similarity is high even though the personal measurement is unavailable. A score threshold alone cannot reliably recognize this distinction.

The selected threshold is the unrounded midpoint **21.306870963924382**. It is provisional: five unanswerable tuning examples are too few to establish stable calibration, and raw BM25 scores depend on query terms and length. Do not adjust this cutoff using the reserved final set. Detailed question decisions are in `refusal_tuning_questions.csv`; the complete candidate sweep is in `refusal_threshold_sweep.csv`; the machine-readable selection is in `refusal_tuning_run.json`. Regenerate with `.venv\Scripts\python.exe scripts\calibrate_refusal.py`.
