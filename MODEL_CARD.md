# Model card: Automotive Manual Assistant

## System and intended use

The service answers English questions about the collected owner manuals by returning an **extractive sentence** and a cited PDF page. It also returns ranked passages and an intent category. It is an educational retrieval system, not an official manufacturer service or a substitute for checking the manual or consulting a qualified professional.

## Components and frozen choices

- **Active retrieval:** SQLite FTS5 BM25 with Porter stemming over the **51,542 section-aware passages**. Searchable fields are model, year, section, and passage text; column weights are `(0, 0, 3.0, 1.5, 1.5, 1.0)` in table order. Query terms are unique alphanumeric tokens after an English stopword list, joined by OR. No source ID oracle filter is used.
- **Intent classifier:** TF-IDF word unigrams/bigrams with lowercasing, stopword removal, sublinear TF, and SAGA logistic regression (`C=1`, `max_iter=5000`). The baseline API loads seed **87**, chosen on the original validation macro F1.
- **Refusal:** return no extractive answer when the top `-bm25` score is below **21.306870963924382**, chosen on the retrieval tuning half only. This score measures keyword matching, not factual support.
- **Answer layer:** choose a sentence from the top five BM25 passages by question-term overlap; cite that passage. This deterministic heuristic can select an irrelevant or incomplete sentence.
- **Compared methods:** fixed-overlap chunking and `intfloat/multilingual-e5-small` (pinned revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`), plus a fine-tuned BERT miniature intent classifier (revision `30b0a37ccaaa32f332884b96992754e246e48c5f`, 20 epochs, batch size 16, learning rate `3e-4`). These comparisons do not change the active baseline.

## Evaluation

On 25 answerable **final** retrieval questions, BM25 section-aware achieved Recall@1 **0.36**, Recall@3 **0.44**, Recall@5 **0.72**, and MRR **0.475**. Of five unanswerable final questions, three were correctly refused and two were wrongly accepted; three answerable questions were wrongly refused. The final manual answer review found **5 correct and supported, 22 wrong, and 3 correctly refused**. These answer ratings reveal that retrieval and extractive sentence selection are still weak despite moderate Recall@5.

The original held-out intent test has 35 questions. Mean macro F1 over seeds 13, 42, and 87 was **0.631 ± 0.015** for TF-IDF and **0.687 ± 0.036** for BERT miniature (population SD). Class-level precision/recall and confusion matrices are in `results/final_evaluation.md`. Baseline CPU median response time was **54.25 ms** over 60 localhost HTTP requests on Maksym Khramtsov's AMD Ryzen 5 7535HS laptop; see `results/cpu_latency_run.json` for method and specifications.

All original model, chunk, preprocessing, and threshold choices were made before the 30 final retrieval questions and held-out classifier test were scored. Detailed run settings, seeds, and runtimes are in `results/experiment_log.csv` and the JSON run records.

## Known failure modes

The most frequent final answer errors were selection of the wrong sentence (7), incomplete answers (5), wrong vehicle manuals (3), and false refusals (3). The system also incorrectly accepted two personal-state questions. `results/final_answer_ratings.csv` gives all 30 judgments with cited passages. The tuning-set sentence reranker improved exact gold-passage selection from 5/23 to 8/23 answered questions, but this did not solve answer correctness. Similar vehicle names and wording can drive a high BM25 score for the wrong source. Diagrams and tables may not survive extraction.

## Checkpoint and corpus provenance

The original BERT checkpoints that produced the committed held-out test results are **not versioned** and were later overwritten locally by a validation-only rerun. That rerun is archived in `results/reruns/validation_2026-12-05/`. A newly trained BERT checkpoint or the current local `api.bert` checkpoint must not be presented as the exact model behind the archived test metrics. The passage CSV hashes also differ from the old E5 tuning run; current E5 embeddings are cached for the current corpus, while the old dense metrics describe an earlier corpus version.

## Deployment and use constraints

The API is intended for local CPU use. It stores a reproducible BM25 index and optional E5 embeddings locally; neither is tracked in Git. Models are also ignored and must be trained on a fresh clone. PDF source links are returned with every passage. The interface displays **Not official advice**. Do not rely on this system for safety-critical driving, maintenance, capacity, or diagnosis decisions without checking the cited manufacturer document and the vehicle's actual configuration.
