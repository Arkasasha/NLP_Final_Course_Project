# Handoff for the remaining project work

## What is ready

- Tasks 1–22 are documented in `results/final_evaluation.md`. Task 23 documentation is in `README.md`, `DATA_CARD.md`, `MODEL_CARD.md`, and `CONTRIBUTIONS.md`; the authors still need to confirm their individual task breakdown. `results/final_answer_ratings.csv` contains the student-verified ratings of all 30 final questions. Task 22's CPU latency measurements are in `results/cpu_latency_run.json` and `results/cpu_latency_requests.csv`.
- The baseline FastAPI service and the simple page at `/` run with BM25 retrieval, a TF-IDF intent classifier, an extractive answer, PDF links, and a visible **Not official advice** notice.
- The BM25 index and E5 embeddings are reproducible with the commands in `README.md`. Their large files and the model checkpoints are intentionally ignored by Git.

## Important experiment distinction

The top-level validation and held-out test CSVs, `experiment_log.md`, and `final_evaluation.md` describe the **original** frozen experiment. A later validation-only classifier rerun is preserved under `results/reruns/validation_2026-12-05/`. The local BERT model directories were overwritten by that rerun **after** the held-out test was saved. The original tested BERT weights are not in Git or available locally. Do not claim that the current `api.bert` checkpoint produced the archived test metrics. Do not score the held-out test again and call it the original one-time evaluation.

The current passage CSV hashes also differ from those in the old dense tuning run. New local E5 embeddings match the current corpus, but the old E5 metrics describe an earlier corpus version; rerun the tuning comparison before directly comparing those old numbers to current BM25 numbers.

Two cleaning stages are kept after merging the remote clean-script work: `scripts/clean_manuals.py` creates the page-marked UTF-8 files in `data/automotive/clean_txts/` from PDFs (requires PyMuPDF), while `scripts/clean_pages.py` builds `data/cleaned_pages.csv` from the raw extracted TXT files in `data/automotive/manuals/` using only the standard library. The prepared passage CSVs and final evaluation are unchanged by this merge.

## Start the baseline from a fresh clone

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-api.txt
.venv\Scripts\python.exe scripts\train_intent_classifiers.py --model tfidf
.venv\Scripts\python.exe -m scripts.build_retrieval_index
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`. Training may rewrite validation CSV runtimes; inspect those changes before committing. For E5 assets, install `requirements-dense.txt` and run `python -m scripts.build_dense_embeddings --strategy both`.

## Remaining tasks from Week 3

1. Both authors report joint work and a 50/50 contribution split in `CONTRIBUTIONS.md`. The identity behind the `GrAndezit` Git account remains unconfirmed.
2. Task 24: test the README from a fresh clone. State whether a classmate or the author performed the test.
3. Task 25: prepare the four-page report, live demo, and three-minute backup video.

The authors' joint final question wording and preliminary AI assistance are disclosed in `results/final_evaluation.md` and `CONTRIBUTIONS.md`. The reviewed 20 labels must not be presented as independent blind agreement.
