# Automotive manuals: Week 1, Week 2, and final evaluation

## Scope and data (Week 1)

The working language is English. The collection contains 60 public automotive owner manuals, documented in `../data/manuals.csv` with source URLs and in `../data/rights_review.csv` with reuse notes. Original PDFs are retained; cleaned text and stable page/passage IDs are described in `../data/README.md`. The two chunk sets are `../data/passages_fixed.csv` (55,144 passages) and `../data/passages_section.csv` (51,542 passages). The seven intent categories and 250 source-linked questions are in `../data/questions.csv`. The first 60 questions form 30 retrieval tuning and 30 final questions, with 10 unanswerable questions and 10 paraphrases overall.

Maksym Khramtsov and Oleksandr Buhrii report that they jointly edited and approved the final question wording and vehicle names. An AI assistant helped search for candidate materials and prepare preliminary question drafts. Joint authorship is recorded in `../data/question_authors.csv`. Oleksandr reviewed and assessed 20 proposed passage labels; their first pass was AI-assisted. The reviewed labels matched 18/20 original passage IDs, and both disagreements have evidence-based resolutions in `labeling_20_review.md`. A second AI-assisted pass over 20 additional question IDs matched 19/20 original passage IDs, with one evidence-based resolution in `assistant_labeling_20_review.md`. Neither result is independent blind human labeling. The blank worksheet `../data/independent_labeling_20.csv` remains available for a human pass; no independent inter-annotator agreement is claimed.

## Tuning experiments (Week 1 and Week 2)

All retrieval comparisons used the same 30 `retrieval_tune` questions. Recall and MRR use the 25 answerable questions and exact gold passage IDs.

| Retriever | Chunks | Recall@1 | Recall@3 | Recall@5 | MRR |
|---|---|---:|---:|---:|---:|
| BM25 | Fixed overlap | 0.24 | 0.64 | 0.72 | 0.453 |
| BM25 | Section-aware | 0.24 | 0.72 | **0.76** | **0.482** |
| Multilingual E5 small | Fixed overlap | 0.12 | 0.28 | 0.36 | 0.249 |
| Multilingual E5 small | Section-aware | 0.24 | 0.48 | 0.48 | 0.383 |

BM25 uses SQLite FTS5 with Porter stemming and weighted model, year, section, and passage text. E5 uses pinned revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`, normalized vectors, and the required `query: ` and `passage: ` prefixes. Raw results and runtimes are in `retrieval_tuning_comparison.csv` and `experiment_log.csv`.

The preprocessing hypothesis was that keeping English stopwords would improve intent classification. With the same 177 training and 38 validation questions and a fixed Naive Bayes classifier, removing stopwords instead raised validation macro F1 from 0.656 to 0.698. Detailed scores are in `preprocessing_comparison.csv`.

After the final evaluation was frozen, a separate retrieval preprocessing diagnostic compared retaining versus removing English query stopwords on the 25 answerable **tuning** questions. All other BM25 settings and section-aware chunks were held fixed. The hypothesis that removal would improve exact-passage retrieval was not supported: keeping stopwords gave Recall@1 **0.32** and MRR **0.517**, versus **0.24** and **0.482** with removal; Recall@3 **0.72** and Recall@5 **0.76** matched. This is two extra rank-1 hits in a small set. The frozen deployed configuration and final metrics were not changed. Details are in `retrieval_preprocessing_comparison.csv` and `retrieval_preprocessing_run.json`.

The classifier split groups questions by source manual: 177 train, 38 validation, 35 held-out test. The near-duplicate screening output is `classifier_cross_split_near_duplicates.csv`; intent counts are in `classifier_category_counts.csv`. TF-IDF plus logistic regression and fine-tuned BERT miniature were compared using seeds 13, 42, and 87. Mean validation macro F1 was 0.701 for TF-IDF and 0.672 for BERT. Settings and seed-level measurements are in `intent_classifier_run.json`, `intent_classifier_validation_summary.csv`, and `experiment_log.csv`.

The refusal rule answers when the top BM25 section-aware score is at least **21.306870963924382**. This threshold was selected on `retrieval_tune` only: 23/25 answerable questions accepted and 4/5 unanswerable questions correctly refused. The complete candidate table is `refusal_threshold_sweep.csv`; the selection record is `refusal_tuning_run.json`. A match score does not verify answer correctness.

The categorized failure list is `failure_catalog.csv`, with counts in `failure_summary.csv` and classifier confusion counts in `classifier_confusion_summary.csv`. The machine-readable experiment log records settings, seed, metrics, and runtime in `experiment_log.csv`; `experiment_log.md` provides the detailed analysis. The running baseline is documented in `../README.md`: `POST /ask` returns ranked passages, scores, PDF links, intent, and refusal status.

## Frozen choices and final evaluation (Task 17)

Before final retrieval evaluation, the chosen retriever was SQLite FTS5 BM25 on **section-aware** chunks, using the cleaned English text, Porter tokenizer, query stopword removal, OR query terms, and column weights `(0, 0, 3.0, 1.5, 1.5, 1.0)`. The refusal threshold remained **21.306870963924382**. No choice was tuned on the 30 `retrieval_final` questions. Input hashes, settings, runtime, and metrics are in `final_retrieval_run.json`; question-level output is in `final_retrieval_predictions.csv`. `python -m scripts.evaluate_final` refuses to overwrite an existing final run.

| Final retrieval metric | Result |
|---|---:|
| Recall@1 / @3 / @5 | 0.36 / 0.44 / 0.72 |
| MRR | 0.475 |
| Answerable accepted / wrongly refused | 22 / 3 of 25 |
| Unanswerable correctly refused / wrongly accepted | 3 / 2 of 5 |

The held-out classifier test was evaluated **earlier**, once with six saved checkpoints (three seeds per method), before this combined report. Its mean macro F1 was **0.631** for TF-IDF and **0.687** for BERT miniature; mean accuracy was **0.648** and **0.705** respectively. Exact values are in `intent_classifier_test_summary.csv`, per-seed metrics in `intent_*_test_metrics.csv`, and the test record in `intent_classifier_run.json`. These results must not be used to revise the frozen choices.

The original tested BERT checkpoint files are not versioned and were overwritten locally by a later validation-only training run. The later CSV outputs are archived separately in `reruns/validation_2026-12-05/`; they are not mixed with the frozen test scores. The current local BERT API checkpoint therefore does not have a claim to the archived held-out test result.

## Limits

Final retrieval has only five unanswerable examples, and exact-passage matching can count another useful passage on the same page as a miss. Independent blind labeler evidence remains an assignment gap. The original course brief mentions campus policies; this automotive scope relies on the instructor's approval of any topic.

## Task 19: extractive answer

The baseline and BERT APIs share an extractive answer layer. From the top retrieved passages, it chooses the passage with the strongest question-term overlap in a candidate sentence, then returns that passage, the selected sentence, and its text with the sentence marked in `**bold**`. On refusal, all three answer fields are `null`. The full ranked list, source PDF links, and scores remain available. This is a deterministic text selection method, not a generative answer; relevance is heuristic and should be checked against the linked manual. For the Mazda3 rear-washer example, it selects PDF page 208 and the sentence stating that the washer sprays fluid and the wiper operates.

## Task 18: final metrics and classification errors

The final retrieval metrics are Recall@1 **0.36**, Recall@3 **0.44**, Recall@5 **0.72**, and MRR **0.475**, over the 25 answerable final questions. The 5 unanswerable questions are assessed separately by the refusal counts above. Held-out classifier macro F1 averaged over seeds 13, 42, and 87 is **0.631 ± 0.015** for TF-IDF and **0.687 ± 0.036** for BERT miniature (population standard deviation). The class-level details and confusion matrices below use **seed 42 only**, so they describe 35 distinct test questions rather than counting the same questions three times.

| Actual class | Support | TF-IDF precision | TF-IDF recall | BERT precision | BERT recall |
|---|---:|---:|---:|---:|---:|
| Comfort/access | 5 | 1.000 | 0.600 | 0.800 | 0.800 |
| Controls/driving | 4 | 0.500 | 0.250 | 0.500 | 0.750 |
| Infotainment/connectivity | 6 | 1.000 | 0.833 | 0.833 | 0.833 |
| Maintenance/service | 5 | 0.375 | 0.600 | 0.333 | 0.200 |
| Safety/driver assistance | 4 | 0.667 | 1.000 | 1.000 | 0.750 |
| Specifications/capacities | 5 | 1.000 | 0.400 | 0.667 | 0.400 |
| Warnings/troubleshooting | 6 | 0.556 | 0.833 | 0.556 | 0.833 |

The matrices use rows as actual classes and columns as predictions, in this order: CA = comfort/access, CD = controls/driving, IC = infotainment/connectivity, MS = maintenance/service, SA = safety/driver assistance, SC = specifications/capacities, WT = warnings/troubleshooting.

**TF-IDF, seed 42**

| Actual / predicted | CA | CD | IC | MS | SA | SC | WT |
|---|---:|---:|---:|---:|---:|---:|---:|
| CA | 3 | 0 | 0 | 0 | 2 | 0 | 0 |
| CD | 0 | 1 | 0 | 2 | 0 | 0 | 1 |
| IC | 0 | 1 | 5 | 0 | 0 | 0 | 0 |
| MS | 0 | 0 | 0 | 3 | 0 | 0 | 2 |
| SA | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| SC | 0 | 0 | 0 | 2 | 0 | 2 | 1 |
| WT | 0 | 0 | 0 | 1 | 0 | 0 | 5 |

**BERT miniature, seed 42**

| Actual / predicted | CA | CD | IC | MS | SA | SC | WT |
|---|---:|---:|---:|---:|---:|---:|---:|
| CA | 4 | 1 | 0 | 0 | 0 | 0 | 0 |
| CD | 0 | 3 | 0 | 0 | 0 | 0 | 1 |
| IC | 0 | 1 | 5 | 0 | 0 | 0 | 0 |
| MS | 0 | 1 | 0 | 1 | 0 | 1 | 2 |
| SA | 0 | 0 | 0 | 0 | 3 | 0 | 1 |
| SC | 1 | 0 | 0 | 2 | 0 | 2 | 0 |
| WT | 0 | 0 | 1 | 0 | 0 | 0 | 5 |

Across all three BERT test seeds, the three most frequent confusion types are **maintenance/service → warnings/troubleshooting** (5 predictions, 2 distinct questions), **controls/driving → warnings/troubleshooting** (3 predictions, 1 question), and **maintenance/service → controls/driving** (3 predictions, 1 question). The latter two tie with **warnings/troubleshooting → infotainment/connectivity** (3 predictions, 1 question). These counts reuse the same 35 questions across seeds; they are not independent cases. Full counts and question IDs are in `classifier_confusion_summary.csv`.

## Task 20: manual answer review and failure analysis

`final_answer_ratings.csv` records the question, returned extractive sentence, cited passage and PDF page, gold passage, rating, failure category, and reason for **all 30** `retrieval_final` questions. The student reviewed and confirmed all 30 ratings against the cited passages and gold evidence. The four labels follow the brief exactly in meaning:

| Rating | Count | Rule |
|---|---:|---|
| Correct and supported by the cited passage | 5 | The selected sentence answers the question and its cited passage supports it. |
| Correct but not supported | 0 | A right claim without support in its cited passage. This is uncommon for a verbatim extractive answer. |
| Wrong | 22 | The selected sentence is irrelevant, incomplete, from the wrong vehicle, or the system refuses an answerable question or accepts a personal-state question. |
| Correctly refused | 3 | The manual cannot answer the question and the API refuses. |

The 22 wrong answers are categorized once each:

| Failure category | Count | Question IDs |
|---|---:|---|
| Wrong sentence within retrieved material | 7 | RQ033, RQ040, RQ041, RQ046, RQ054, RQ055, RQ056 |
| Incomplete answer | 5 | RQ036, RQ038, RQ045, RQ048, RQ060 |
| Wrong vehicle | 3 | RQ034, RQ037, RQ051 |
| False refusal | 3 | RQ050, RQ058, RQ059 |
| Personal state falsely accepted | 2 | RQ053, RQ057 |
| Wrong maintenance schedule | 1 | RQ042 |
| Wrong dashboard indicator | 1 | RQ047 |

**Fix tried and measured effect.** The extractive layer's sentence-overlap reranking selects an answer passage from the top five BM25 results instead of automatically citing rank 1. On the 23 **answered, answerable tuning** questions, exact gold-passage selection increased from **5/23** for BM25 rank 1 to **8/23** for sentence reranking, a net gain of 3 questions. One previously correct question was lost, so the change is not uniformly better. Question-level before/after results are in `extractive_reranking_tuning_comparison.csv`. This diagnostic uses only `retrieval_tune`; it does not revise the frozen retriever or threshold using final questions. Exact gold ID is a proxy for useful support, not a direct measure of answer correctness. The final ratings above expose remaining problems and were not used to tune another fix.

## Task 21: saved assets and front end

`scripts/build_retrieval_index.py` persists the selected section-aware SQLite FTS5 index and a source-hash manifest under `results/retrieval_assets/`. The API validates and reuses the saved index on startup, rebuilding only when the passage CSV changes. `scripts/build_dense_embeddings.py` persists the pinned E5 embeddings for both passage sets under `results/dense_cache/`, with source hashes and resumable progress records. Both artifact directories are ignored by Git and can be recreated using the commands in `../README.md`. The active API remains BM25; E5 embeddings are retained for the dense retrieval experiment.

The current passage CSV hashes differ from those recorded by the earlier `dense_tuning_run.json`; the saved embeddings reflect the current corpus, while the old dense metrics reflect an earlier version. Rerun the dense tuning comparison before directly comparing those old numbers to current BM25 results.

The baseline and BERT APIs serve a small page at `/`. It calls `/ask`, shows the extracted answer and source PDF, lists ranked passages, and keeps a prominent **Not official advice** notice visible above the form.

## Task 22: CPU response time

The baseline `POST /ask` endpoint was measured over **60 distinct questions** sent by `urllib` over localhost HTTP to Uvicorn, with `top_k=5`. Questions were selected round-robin across all seven intents from classifier train/validation rows, excluding both `retrieval_final` and the classifier held-out test. Request order was shuffled with seed 42. Five warmup requests were excluded. The server was already running with the persisted BM25 index and TF-IDF model loaded; startup and index-building time are not included. The baseline uses CPU only, even though the machine also has a GPU.

| Latency statistic | Result |
|---|---:|
| Median | **54.250 ms** |
| Mean | 55.343 ms |
| 95th percentile | 70.509 ms |
| Minimum / maximum | 30.409 / 94.345 ms |

The measurement was run on **Maksym Khramtsov's computer**: an **AMD Ryzen 5 7535HS** with **6 physical cores, 12 logical processors, and 15.31 GiB RAM**, running **Windows 10 (build 19045)** and **Python 3.11.9**. The server used FastAPI 0.165.2, Uvicorn 0.55.0, and scikit-learn 1.8.0. Six of the 60 responses were refusals. Exact request times, question IDs, machine details, and the measurement method are in `cpu_latency_requests.csv` and `cpu_latency_run.json`. These are local machine measurements, not a latency guarantee on another laptop.

## Task 23: reproducibility and disclosure

The repository root `README.md` gives install, indexing, training, tuning, final-reproduction, API, and latency commands. `requirements.txt` pins the direct Python dependencies used for the complete pipeline. `DATA_CARD.md` and `MODEL_CARD.md` describe sources, rights, labels, frozen settings, results, and known failures. `CONTRIBUTIONS.md` discloses AI-assistant use and records the authors' reported joint work and 50/50 contribution split. `../data/question_authors.csv` records joint authorship of the final wording for each question.
