# BM25 tuning baseline

Run `.venv\Scripts\python.exe scripts\evaluate_bm25.py` from the repository root. The script builds a temporary SQLite FTS5 index for each chunking strategy, searches the 30 `retrieval_tune` questions across all 60 manuals, and writes `bm25_tuning_metrics.csv`, `bm25_tuning_predictions.csv`, and `bm25_tuning_run.json` here. It does not search or score the 30 reserved `retrieval_final` questions.

The FTS5 index uses Porter stemming and BM25. It searches model, year, section, and passage text; it does not use the worksheet's `source_id` as an oracle filter. The query is an OR of unique alphanumeric terms after a small English stopword list. Column weights and runtimes are recorded in the JSON file.

Recall@1, Recall@3, Recall@5, and MRR use exact gold passage IDs. The denominator is the 25 answerable tuning questions. The 5 unanswerable tuning questions are searched for inspection but excluded from these metrics because they have no gold passage. An exact-ID miss can still retrieve a different supporting passage on the same PDF page; inspect the prediction file before interpreting individual errors.

The questions were AI-authored and subsequently reviewed by the student. The project plan calls for student-written evaluation questions, so confirm with the instructor whether reviewed AI-authored questions satisfy that requirement before presenting the numbers as final assignment evidence.

`dense_retrieval_comparison.md` reports the multilingual E5 small comparison on the same tuning questions and full fixed/section passage sets. The raw comparison is in `retrieval_tuning_comparison.csv`.

`intent_classifier_comparison.md` reports the separate 250-question intent-classification experiment: TF-IDF plus logistic regression and a fine-tuned BERT miniature, three seeds each, with validation and held-out test results.

`refusal_threshold_report.md` records the BM25 section-aware refusal threshold selected from the retrieval tuning split only, with answer/refusal counts at several cutoffs. The reserved retrieval final split remains unused.

`experiment_log.md` and `experiment_log.csv` consolidate settings, seeds, metrics, and runtime for the completed retrieval, preprocessing, refusal, and classifier experiments. `failure_catalog.csv`, `failure_summary.csv`, and `classifier_confusion_summary.csv` start the categorized failure list.
