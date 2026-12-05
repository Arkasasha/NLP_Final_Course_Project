# Automotive Manual Assistant

Two-author project by **Maksym Khramtsov and Oleksandr Buhrii** for FMISB21501 Text and Natural Language Processing. The assistant retrieves cited passages from automotive manuals, classifies question intent, and refuses questions when the retrieval score falls below a tuned threshold.

Week 1 and Week 2 evidence and the final evaluation are in [results/final_evaluation.md](results/final_evaluation.md). Read the [data card](DATA_CARD.md), [model card](MODEL_CARD.md), [contribution log](CONTRIBUTIONS.md), and [handoff](HANDOFF.md) for provenance and limitations. Data schemas are in [data/README.md](data/README.md).

The baseline API uses section-aware passages, SQLite FTS5 BM25 retrieval, the TF-IDF plus logistic regression intent model (seed 87, selected by validation macro-F1), and the refusal threshold tuned on the retrieval tuning split. It runs on a CPU.

## Install from a fresh clone

These commands are for PowerShell on Windows with **Python 3.11**. Run them from the repository root:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` pins the direct dependencies used for the complete pipeline. The environment used for the reported CPU measurement was Python **3.11.9** on Windows 10; transitive package versions and other machines may differ. `requirements-api.txt` is a smaller API-only install; `requirements-dense.txt` adds E5 support. The original PDFs, cleaned CSVs, questions, and recorded results are tracked; model weights, SQLite index, and embedding caches are generated locally.

## Saved retrieval assets and web page

Build the persistent BM25 index from the cleaned passage CSV:

```powershell
.venv\Scripts\python.exe -m scripts.build_retrieval_index
```

The index is saved in `results/retrieval_assets/bm25_section.db`, with a manifest containing the passage-file SHA-256, tokenizer, column weights, and passage count. The API reuses it on later starts and rebuilds it if the passage CSV changes. This local artifact is ignored by Git because it is about 110 MB; the command reproduces it from tracked data.

To save the E5 embeddings for both passage sets used in the dense-retrieval experiment:

```powershell
.venv\Scripts\python.exe -m scripts.build_dense_embeddings --strategy both
```

The embeddings are saved as `results/dense_cache/section.npy` and `fixed.npy`, with JSON manifests containing the pinned E5 revision, passage-file hash, vector dimensions, and completed batch count. The command resumes interrupted encoding. These large local artifacts are ignored by Git. The running API uses the saved BM25 index; it does not load E5 embeddings.

The current passage CSV hashes differ from the hashes recorded in the earlier `results/dense_tuning_run.json`. These new embeddings match the current corpus; the old dense tuning metrics describe an earlier corpus version and should be rerun before making a direct comparison with current BM25 results.

## Run the baseline API

Train the baseline intent classifier (the ignored model file is absent in a fresh clone), then start the server:

```powershell
.venv\Scripts\python.exe scripts\train_intent_classifiers.py --model tfidf
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

The trained model file `models/intent_tfidf_seed_87.joblib`, `data/passages_section.csv`, and `results/refusal_tuning_run.json` must exist. The BM25 index is built and saved on the first server start if it is missing. Training can rewrite tracked validation CSV runtimes; inspect such differences before committing them.

Open `http://127.0.0.1:8000/` for the simple web page. It shows the extracted answer, cited PDF page, ranked passages, and a visible notice that answers are not official advice.

Send a question:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ask -ContentType application/json -Body '{"question":"On my 2024 Mazda3, does using the rear washer also move the rear wiper?","top_k":5}'
```

`POST /ask` returns the predicted intent and confidence, ranked passage text with BM25 evidence scores and PDF page links, the top evidence score and refusal threshold, and a refusal message when the score is too low. Its extractive answer fields are `best_passage`, `key_sentence`, and `highlighted_text` (the selected sentence wrapped in `**`); they are `null` on refusal. The answer sentence is copied from a retrieved passage, never generated. `GET /health` reports whether the index has loaded. API documentation is at `http://127.0.0.1:8000/docs`.

The refusal score measures keyword match strength; it does not verify whether a passage answers the question. The tuned threshold can refuse answerable questions or accept unsupported ones.

## Run the BERT API

The second API uses the fine-tuned BERT miniature intent checkpoint `models/intent_bert_seed_42`, selected in the original validation run. It uses the same section-aware BM25 retriever, passages, response format, and refusal threshold as the baseline. The currently local BERT checkpoint came from a later validation-only rerun and is **not** the exact checkpoint behind the archived held-out test metrics; see [HANDOFF.md](HANDOFF.md) and [the rerun record](results/reruns/validation_2026-12-05/README.md).

```powershell
.venv\Scripts\python.exe -m uvicorn api.bert:app --host 127.0.0.1 --port 8001
```

Open `http://127.0.0.1:8001/docs` or send the same `POST /ask` JSON body to port 8001. For example:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8001/ask -ContentType application/json -Body '{"question":"On my 2024 Mazda3, is there a cruise control?","top_k":5}'
```

To train BERT checkpoints in a fresh clone, run `.venv\Scripts\python.exe scripts\train_intent_classifiers.py --model transformer`, then `--model summary` for validation summaries. Training downloads the pinned pretrained model on the first run. New checkpoints are a new run, not the original archived held-out test checkpoints. The BERT API loads the locally saved seed-42 checkpoint on CPU. Because refusal still depends on BM25, BERT does not change a false refusal caused by a low retrieval score.

## Measure CPU latency

Start the baseline API on port 8765, then run the benchmark in a second terminal:

```powershell
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8765
.venv\Scripts\python.exe -m scripts.measure_cpu_latency --url http://127.0.0.1:8765/ask --count 60 --warmup 5 --machine-owner "Maksym Khramtsov"
```

The script sends 60 distinct train/validation questions through localhost HTTP, excluding both held-out splits. It saves per-question times in `results/cpu_latency_requests.csv` and summary statistics plus machine specifications in `results/cpu_latency_run.json`. Five warmup requests, server startup, model loading, and index construction are excluded from the measured median.

## Rebuild data and run development evaluations

The repository already includes the cleaned passages and labeled questions. The following commands **overwrite tracked derived files**; run them in an isolated clone or worktree if you want to reproduce the pipeline while preserving the submitted artifacts. The initial raw TXT and PDF files remain in `data/automotive/manuals/`.

```powershell
.venv\Scripts\python.exe scripts\extract_manuals.py
.venv\Scripts\python.exe scripts\clean_manuals.py
.venv\Scripts\python.exe scripts\clean_pages.py
.venv\Scripts\python.exe scripts\chunk_manuals.py
.venv\Scripts\python.exe scripts\split_classifier.py
```

`clean_manuals.py` creates the page-marked `clean_txts/` copies from PDFs using PyMuPDF. `clean_pages.py` separately creates `data/cleaned_pages.csv` from the initial extracted TXT files; chunking reads that CSV. Rebuilding with changed text can change passage IDs and invalidate gold labels. The initial TXT and the cleaned TXT are both retained for audit.

The development comparisons and threshold selection use **only tuning or classifier validation data**:

```powershell
.venv\Scripts\python.exe scripts\evaluate_bm25.py
.venv\Scripts\python.exe scripts\evaluate_dense.py
.venv\Scripts\python.exe scripts\compare_preprocessing.py
.venv\Scripts\python.exe scripts\train_intent_classifiers.py --model tfidf
.venv\Scripts\python.exe scripts\train_intent_classifiers.py --model transformer
.venv\Scripts\python.exe scripts\train_intent_classifiers.py --model summary
.venv\Scripts\python.exe scripts\calibrate_refusal.py
.venv\Scripts\python.exe scripts\build_experiment_log.py
```

`evaluate_dense.py` requires the E5 model and can reuse the saved embeddings. The currently tracked passage CSVs differ from the corpus hashes in the older dense tuning report; a rerun is a **new comparison**, not a reproduction of those old numbers. The 250-question classifier split uses seed **42**; the three classifier training seeds are **13, 42, 87**. The latency question-order seed is **42**. E5 and BERT model revisions, chunk sizes, BM25 field weights, and the frozen refusal threshold are recorded in [MODEL_CARD.md](MODEL_CARD.md) and the JSON run artifacts. `scripts/evaluate_final.py` blocks overwriting the original final output.

| Fixed choice | Value |
|---|---|
| Classifier source-document split seed | 42 |
| TF-IDF and BERT training seeds | 13, 42, 87 |
| Selected baseline TF-IDF seed | 87 |
| Original BERT validation-selected seed | 42 |
| Latency question-order seed | 42 |
| BM25 section-aware refusal threshold | 21.306870963924382 |

For a separate **reproduction** of the final retrieval evaluation, use an output directory that does not contain the original run:

```powershell
.venv\Scripts\python.exe -m scripts.evaluate_final --output-dir results/reproductions/task17
```

The original classifier held-out test was run with `.venv\Scripts\python.exe scripts\train_intent_classifiers.py --model test` **once** using checkpoints that are no longer available. Running that command after fresh training creates a new test run and overwrites tracked test artifacts; do not describe it as the original result. The committed original test metrics and predictions are under `results/`. Results from the later validation-only classifier rerun are under `results/reruns/validation_2026-12-05/`.

## Data rights, AI use, and contributions

The manuals are public, but permission to redistribute their full content has not been established; `data/rights_review.csv` has no completed rows. Maksym Khramtsov and Oleksandr Buhrii report joint authorship of the final wording of all 250 questions and the vehicle names, with a 50/50 division of their project work; `data/question_authors.csv` records the joint attribution. An AI assistant helped find candidate materials and prepare question drafts; both authors edited and approved the final questions. It also helped with code, analysis, and documentation. The human review of 20 proposed labels and a separate AI-assisted pass over 20 additional question IDs are documented in [results/labeling_20_review.md](results/labeling_20_review.md) and [results/assistant_labeling_20_review.md](results/assistant_labeling_20_review.md). No independent blind human agreement is claimed. See [DATA_CARD.md](DATA_CARD.md) and [CONTRIBUTIONS.md](CONTRIBUTIONS.md).
