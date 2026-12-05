# Automotive Manual Assistant

Solo project for FMISB21501 Text and Natural Language Processing. The assistant retrieves cited passages from automotive manuals, classifies question intent, and refuses questions when the retrieval score falls below a tuned threshold.

Week 1 and Week 2 evidence and the final evaluation are in [results/final_evaluation.md](results/final_evaluation.md). Data schemas are in [data/README.md](data/README.md).

The baseline API uses section-aware passages, SQLite FTS5 BM25 retrieval, the TF-IDF plus logistic regression intent model (seed 87, selected by validation macro-F1), and the refusal threshold tuned on the retrieval tuning split. It runs on a CPU.

## Saved retrieval assets and web page

Build the persistent BM25 index from the cleaned passage CSV:

```powershell
python -m scripts.build_retrieval_index
```

The index is saved in `results/retrieval_assets/bm25_section.db`, with a manifest containing the passage-file SHA-256, tokenizer, column weights, and passage count. The API reuses it on later starts and rebuilds it if the passage CSV changes. This local artifact is ignored by Git because it is about 110 MB; the command reproduces it from tracked data.

To save the E5 embeddings for both passage sets used in the dense-retrieval experiment:

```powershell
python -m pip install -r requirements-dense.txt
python -m scripts.build_dense_embeddings --strategy both
```

The embeddings are saved as `results/dense_cache/section.npy` and `fixed.npy`, with JSON manifests containing the pinned E5 revision, passage-file hash, vector dimensions, and completed batch count. The command resumes interrupted encoding. These large local artifacts are ignored by Git. The running API uses the saved BM25 index; it does not load E5 embeddings.

The current passage CSV hashes differ from the hashes recorded in the earlier `results/dense_tuning_run.json`. These new embeddings match the current corpus; the old dense tuning metrics describe an earlier corpus version and should be rerun before making a direct comparison with current BM25 results.

## Run the baseline API

From the repository root, activate the virtual environment and install the API dependencies if needed:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-api.txt
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

The trained model file `models/intent_tfidf_seed_87.joblib`, `data/passages_section.csv`, and `results/refusal_tuning_run.json` must exist. If the model is missing, run `python scripts/train_intent_classifiers.py --model tfidf` first. The BM25 index is built and saved on the first server start if it is missing.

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

The BERT classifier runs on CPU and loads the locally saved checkpoint; it does not download the model at API startup. Because refusal still depends on BM25, BERT does not change a false refusal caused by a low retrieval score.

## Measure CPU latency

Start the baseline API on port 8765, then run the benchmark in a second terminal:

```powershell
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8765
.venv\Scripts\python.exe -m scripts.measure_cpu_latency --url http://127.0.0.1:8765/ask --count 60 --warmup 5 --machine-owner "Maksym Khramtsov"
```

The script sends 60 distinct train/validation questions through localhost HTTP, excluding both held-out splits. It saves per-question times in `results/cpu_latency_requests.csv` and summary statistics plus machine specifications in `results/cpu_latency_run.json`. Five warmup requests, server startup, model loading, and index construction are excluded from the measured median.
