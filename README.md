# Automotive Manual Assistant

Solo project for FMISB21501 Text and Natural Language Processing. The assistant retrieves cited passages from automotive manuals, classifies question intent, and refuses questions when the retrieval score falls below a tuned threshold.

Week 1 and Week 2 evidence and the final evaluation are in [results/final_evaluation.md](results/final_evaluation.md). Data schemas are in [data/README.md](data/README.md).

The baseline API uses section-aware passages, SQLite FTS5 BM25 retrieval, the TF-IDF plus logistic regression intent model (seed 87, selected by validation macro-F1), and the refusal threshold tuned on the retrieval tuning split. It runs on a CPU.

## Run the baseline API

From the repository root, activate the virtual environment and install the API dependencies if needed:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-api.txt
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

The trained model file `models/intent_tfidf_seed_87.joblib`, `data/passages_section.csv`, and `results/refusal_tuning_run.json` must exist. If the model is missing, run `scripts/train_intent_classifiers.py` first. The BM25 index is built when the server starts.

Send a question:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ask -ContentType application/json -Body '{"question":"On my 2024 Mazda3, does using the rear washer also move the rear wiper?","top_k":5}'
```

`POST /ask` returns the predicted intent and confidence, ranked passage text with BM25 evidence scores and PDF page links, the top evidence score and refusal threshold, and a refusal message when the score is too low. Its extractive answer fields are `best_passage`, `key_sentence`, and `highlighted_text` (the selected sentence wrapped in `**`); they are `null` on refusal. The answer sentence is copied from a retrieved passage, never generated. `GET /health` reports whether the index has loaded. API documentation is at `http://127.0.0.1:8000/docs`.

The refusal score measures keyword match strength; it does not verify whether a passage answers the question. The tuned threshold can refuse answerable questions or accept unsupported ones.

## Run the BERT API

The second API uses the fine-tuned BERT miniature intent checkpoint `models/intent_bert_seed_42`, selected by validation macro-F1. It uses the same section-aware BM25 retriever, passages, response format, and refusal threshold as the baseline, so changing APIs changes only the intent classifier.

```powershell
.venv\Scripts\python.exe -m uvicorn api.bert:app --host 127.0.0.1 --port 8001
```

Open `http://127.0.0.1:8001/docs` or send the same `POST /ask` JSON body to port 8001. For example:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8001/ask -ContentType application/json -Body '{"question":"On my 2024 Mazda3, is there a cruise control?","top_k":5}'
```

The BERT classifier runs on CPU and loads the locally saved checkpoint; it does not download the model at API startup. Because refusal still depends on BM25, BERT does not change a false refusal caused by a low retrieval score.
