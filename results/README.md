# Results

Start with [final_evaluation.md](final_evaluation.md). It combines the Week 1 and Week 2 evidence, frozen settings, and Task 17 results. The repository-level `DATA_CARD.md`, `MODEL_CARD.md`, `CONTRIBUTIONS.md`, and `requirements.txt` document the data, model, authorship, and environment.

`experiment_log.md` contains detailed experiment and failure analysis. `experiment_log.csv` records settings, seeds, metrics, and runtime; `failure_catalog.csv` and `failure_summary.csv` record categorized errors. Other CSV and JSON files are the underlying run artifacts and question-level predictions.

The original 30 final retrieval questions were evaluated once by `python -m scripts.evaluate_final`. The saved `final_retrieval_run.json` prevents accidental overwrite; `--output-dir results/reproductions/task17` produces a separate reproduction. The held-out classifier test was evaluated earlier and is recorded in `intent_classifier_run.json` and `intent_classifier_test_summary.csv`.

`final_answer_ratings.csv` contains the Task 20 answer review for all 30 final questions. `extractive_reranking_tuning_comparison.csv` measures the extractive passage-selection fix on tuning questions only.

`reruns/validation_2026-12-05/` preserves a later validation-only classifier rerun. Its CSVs must not be mixed with the canonical held-out test results; see its README and `../HANDOFF.md`.

`cpu_latency_run.json` and `cpu_latency_requests.csv` record the Task 22 CPU-only baseline latency measurement over 60 localhost HTTP requests. Reproduce it with `python -m scripts.measure_cpu_latency` while the baseline server is running on port 8765.
