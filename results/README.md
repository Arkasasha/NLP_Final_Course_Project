# BM25 tuning baseline

Run `.venv\Scripts\python.exe scripts\evaluate_bm25.py` from the repository root. The script builds a temporary SQLite FTS5 index for each chunking strategy, searches the 30 `retrieval_tune` questions across all 60 manuals, and writes `bm25_tuning_metrics.csv`, `bm25_tuning_predictions.csv`, and `bm25_tuning_run.json` here. It does not search or score the 30 reserved `retrieval_final` questions.

The FTS5 index uses Porter stemming and BM25. It searches model, year, section, and passage text; it does not use the worksheet's `source_id` as an oracle filter. The query is an OR of unique alphanumeric terms after a small English stopword list. Column weights and runtimes are recorded in the JSON file.

Recall@1, Recall@3, Recall@5, and MRR use exact gold passage IDs. The denominator is the 25 answerable tuning questions. The 5 unanswerable tuning questions are searched for inspection but excluded from these metrics because they have no gold passage. An exact-ID miss can still retrieve a different supporting passage on the same PDF page; inspect the prediction file before interpreting individual errors.

These questions were AI-authored drafts. The project plan calls for student-written evaluation questions, so these numbers are a provisional pipeline baseline, not a final assignment result. Rewrite and re-label questions yourself before using the metrics as final evidence.
