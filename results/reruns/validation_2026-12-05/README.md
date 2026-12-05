# Validation-only classifier rerun, 2026-12-05

These five CSV files preserve a local rerun of the intent classifiers. The rerun happened **after** the held-out test outputs in `../../intent_*_test_*.csv` were saved. It was not used to select the frozen models or rewrite the final test results.

The local `models/intent_bert_seed_{13,42,87}` checkpoints were overwritten by this rerun. Their weight-file SHA-256 values are in `manifest.json`; model files are ignored by Git and are not included here. Local seed-42 checkpoint predictions were checked against this folder's 38 validation predictions and match exactly. The original checkpoints that produced the committed test outputs are no longer available locally, so the current BERT API checkpoint must **not** be presented as the exact checkpoint evaluated in the final test.

Canonical validation CSVs at the top level of `results/` were restored to the committed, pre-rerun version so they remain consistent with `experiment_log.md` and `final_evaluation.md`. This folder is retained as a separate reproducibility record. Do not copy its CSVs over the canonical files without updating the full experiment record and explaining the later training run.
