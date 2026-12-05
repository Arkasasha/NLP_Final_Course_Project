# Experiment log and failure list

This log summarizes tuning experiments and a later diagnostic. The machine-readable `experiment_log.csv` has **21 run rows**, each with settings, seed (when applicable), metrics, runtime scope, and a link to the original result artifact. Regenerate it with `.venv\Scripts\python.exe scripts\build_experiment_log.py`. Retrieval and refusal choices used only `retrieval_tune`; the later one-time `retrieval_final` evaluation is documented in `final_evaluation.md`. Intent classification uses the document-grouped 177/38/35 train/validation/test split from the 250-question dataset. Its held-out test set was evaluated after model settings were fixed.

## Retrieval experiments

All four rows search the complete fixed-overlap or section-aware corpus and score 25 answerable tuning questions (five unanswerable questions are excluded from Recall and MRR). BM25 uses SQLite FTS5 with Porter stemming and weighted model/year/section/text fields. Dense retrieval uses multilingual E5 small, revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`, with `query: ` and `passage: ` prefixes, normalized 384-dimensional vectors, and CUDA.

| Method | Chunks | Recall@5 | MRR | Runtime recorded |
|---|---|---:|---:|---:|
| BM25 | Fixed overlap | 0.72 | 0.453 | 5.994 s, index + 30 searches |
| BM25 | Section-aware | 0.76 | 0.482 | 5.531 s, index + 30 searches |
| Multilingual E5 small | Fixed overlap | 0.36 | 0.249 | 295.461 s, initial corpus embedding; cached 30-query search 0.172 s |
| Multilingual E5 small | Section-aware | 0.48 | 0.383 | 325.956 s, initial corpus embedding; cached 30-query search 0.148 s |

## Preprocessing and refusal experiments

A separate **retrieval query preprocessing** comparison was run after the frozen final evaluation, using only the 25 answerable `retrieval_tune` questions. The hypothesis was that removing common English words would improve exact-passage retrieval. The corpus, section-aware chunks, BM25 index, query OR operator, weights, and scoring stayed fixed. Only query stopword removal changed. These rows are a post-final diagnostic and did **not** change the deployed search or threshold.

| Query preprocessing | Recall@1 | Recall@3 | Recall@5 | MRR | Search time |
|---|---:|---:|---:|---:|---:|
| Keep stopwords | 0.32 | 0.72 | 0.76 | 0.517 | 5.507 s |
| Remove stopwords (frozen baseline) | 0.24 | 0.72 | 0.76 | 0.482 | 4.215 s |

The hypothesis was not supported: keeping stopwords retrieved the exact passage at rank 1 for two more questions, while Recall@3 and @5 were unchanged. This 25-question diagnostic is too small to establish a reliable improvement. Settings and question-level predictions are in `retrieval_preprocessing_run.json` and `retrieval_preprocessing_predictions.csv`.

The following comparison concerns **classifier input preprocessing**, not retrieval:

The preprocessing comparison holds a lowercase-unigram multinomial Naive Bayes model (`alpha=1`) and 177/38 classifier train/validation questions fixed. The sole choice is retaining or removing the explicit English stopword list. Runtimes include fitting and validation prediction, not file I/O.

| Choice | Validation macro F1 | Accuracy | Runtime |
|---|---:|---:|---:|
| Keep stopwords | 0.656 | 0.684 | 0.002258 s |
| Remove stopwords | 0.698 | 0.711 | 0.002213 s |

The refusal sweep uses BM25 section-aware top-passage score `-bm25` and selects threshold **21.3069** by balanced answerability accuracy on 25 answerable and five unanswerable tuning questions. It answers 24, refuses six, correctly refuses four, wrongly refuses two answerable questions, and wrongly answers one unanswerable question. Balanced accuracy is **0.86**; the index, scoring, and threshold sweep took **3.318 s**. The full threshold table is in `refusal_threshold_sweep.csv`.

### Refusal threshold analysis

The API answers only when the highest ranked passage has `-bm25 >= 21.306870963924382`. The threshold controls the balance between accepting answerable questions and refusing unsupported ones. These counts come from the **30 retrieval tuning questions**, not the reserved final set:

| Threshold | Answered | Refused | Answerable answered / 25 | Unanswerable correctly refused / 5 | Balanced accuracy |
|---:|---:|---:|---:|---:|---:|
| 16.289 | 30 | 0 | 25 | 0 | 0.50 |
| 20.311 | 27 | 3 | 24 | 2 | 0.68 |
| **21.307 (selected)** | **24** | **6** | **23** | **4** | **0.86** |
| 21.934 | 22 | 8 | 21 | 4 | 0.82 |
| 27.557 | 10 | 20 | 10 | 5 | 0.70 |

At the selected threshold, **2/25 answerable questions are wrongly refused** (`RQ003`, `RQ016`) and **1/5 unanswerable questions is wrongly accepted** (`RQ019`). Refusal precision is **4/6 = 0.667** and refusal recall is **4/5 = 0.800**. The small set of five unanswerable tuning questions makes these estimates sensitive to individual examples.

An additional manual API check asked, “On my 2024 Mazda3, is there a cruise control?” The endpoint predicted `controls_driving` and refused because its top score **15.1949** is below **21.3069**, although returned passage `M001-P0326-S001` (rank 4; score **14.3144**) explains how to turn on and set cruise control. This is an observed **false refusal for the manual-feature question**; it is outside the 30-question tuning set and is not included in the counts above. The manual passage does not establish whether a particular vehicle has the feature installed. The example shows that a top-passage keyword score can miss useful evidence farther down the ranking. The threshold remains unchanged pending evaluation on appropriately labeled additional questions; the reserved final set must not be used to tune it.

## Intent classification experiments log

Each method has seeds **13, 42, 87** on identical source-grouped rows. TF-IDF uses lowercased word unigrams/bigrams, the chosen stopword removal, sublinear TF, and SAGA logistic regression (`C=1`). BERT miniature is a two-layer, 4.39-million-parameter pretrained model fine-tuned with 96-token inputs, AdamW, learning rate `3e-4`, batch size 16, and 20 epochs. Per-seed metrics and exact settings are in `experiment_log.csv` and `intent_classifier_run.json`.

| Method | Validation macro F1, mean ± SD | Test macro F1, mean ± SD | Validation runtime by seed | Test inference runtime by seed |
|---|---:|---:|---|---|
| TF-IDF + logistic regression | 0.701 ± 0.025 | 0.631 ± 0.015 | 0.031, 0.014, 0.017 s | 0.024, 0.014, 0.014 s |
| Fine-tuned BERT miniature | 0.672 ± 0.041 | 0.687 ± 0.036 | 4.027, 2.162, 2.202 s | 2.001, 0.097, 0.092 s |

The validation runtime covers model fitting and validation scoring, excluding model download and checkpoint saving. The test runtime covers loading a saved checkpoint and test inference; the first BERT load is slower because it initializes the model and CUDA context. These timings are machine-specific.

### Additional held-out test metrics

Values are mean ± population standard deviation across seeds 13, 42, and 87. Higher is better for every metric shown here.

| Metric | TF-IDF + logistic regression | Fine-tuned BERT miniature | What it evaluates |
|---|---:|---:|---|
| Accuracy | 0.648 ± 0.013 | **0.705 ± 0.036** | Fraction of the 35 test questions classified correctly. |
| Macro precision | 0.708 ± 0.019 | **0.724 ± 0.052** | For each intent, the fraction of predictions of that intent that are correct; then an equal-weight average over intents. |
| Macro recall / balanced accuracy | 0.631 ± 0.015 | **0.694 ± 0.033** | For each intent, the fraction of its actual questions found; then an equal-weight average. |
| Macro F1 | 0.631 ± 0.015 | **0.687 ± 0.036** | Equal-weight average of per-intent F1, which balances precision and recall. |
| Weighted F1 | 0.646 ± 0.013 | **0.693 ± 0.038** | Per-intent F1 averaged according to the number of test questions in each intent. |
| Matthews correlation coefficient (MCC) | 0.596 ± 0.016 | **0.660 ± 0.042** | Overall association between predictions and correct labels; 1 is perfect, 0 is approximately chance-level, and −1 is strongly opposed. |

For this single-label multiclass task, micro F1 equals accuracy, so it is not shown as a separate row. Macro metrics matter because each test intent has only four to six questions; weighted metrics give more influence to the intents with six.

### Per-intent test F1

Each value below is the mean of that intent's F1 across the three seeds. `Support` is the number of actual test questions in that intent. One additional mistake can move a category's score substantially.

| Intent | Support | TF-IDF F1 | BERT F1 |
|---|---:|---:|---:|
| Comfort/access | 5 | 0.739 | **0.756** |
| Controls/driving | 4 | 0.333 | **0.589** |
| Infotainment/connectivity | 6 | **0.909** | 0.893 |
| Maintenance/service | 5 | **0.462** | 0.369 |
| Safety/driver assistance | 4 | 0.739 | **0.821** |
| Specifications/capacities | 5 | 0.571 | **0.683** |
| Warnings/troubleshooting | 6 | 0.667 | **0.701** |

### Confusion matrices (seed 42)

Rows are the **actual** intent and columns are the **predicted** intent. Diagonal cells are correct classifications; off-diagonal cells are errors. These matrices show one fixed seed rather than mixing three predictions for each of the same 35 questions.

Codes: `CA` comfort/access; `CD` controls/driving; `IC` infotainment/connectivity; `MS` maintenance/service; `SA` safety/driver assistance; `SC` specifications/capacities; `WT` warnings/troubleshooting.

**TF-IDF + logistic regression**

| Actual \ Predicted | CA | CD | IC | MS | SA | SC | WT |
|---|---:|---:|---:|---:|---:|---:|---:|
| CA | **3** | 0 | 0 | 0 | 2 | 0 | 0 |
| CD | 0 | **1** | 0 | 2 | 0 | 0 | 1 |
| IC | 0 | 1 | **5** | 0 | 0 | 0 | 0 |
| MS | 0 | 0 | 0 | **3** | 0 | 0 | 2 |
| SA | 0 | 0 | 0 | 0 | **4** | 0 | 0 |
| SC | 0 | 0 | 0 | 2 | 0 | **2** | 1 |
| WT | 0 | 0 | 0 | 1 | 0 | 0 | **5** |

**Fine-tuned BERT miniature**

| Actual \ Predicted | CA | CD | IC | MS | SA | SC | WT |
|---|---:|---:|---:|---:|---:|---:|---:|
| CA | **4** | 1 | 0 | 0 | 0 | 0 | 0 |
| CD | 0 | **3** | 0 | 0 | 0 | 0 | 1 |
| IC | 0 | 1 | **5** | 0 | 0 | 0 | 0 |
| MS | 0 | 1 | 0 | **1** | 0 | 1 | 2 |
| SA | 0 | 0 | 0 | 0 | **3** | 0 | 1 |
| SC | 1 | 0 | 0 | 2 | 0 | **2** | 0 |
| WT | 0 | 0 | 1 | 0 | 0 | 0 | **5** |

For example, BERT labeled two of the five maintenance/service questions as warnings/troubleshooting in seed 42. The predictions for `RQ118` and `RQ127` are part of the possible label-overlap issue noted below. The matrices are descriptive: the mean and standard deviation above are the appropriate three-seed comparison.

## Categorized failures

`failure_catalog.csv` lists question IDs and observations; `failure_summary.csv` counts categories; `classifier_confusion_summary.csv` groups intent confusions and shows both prediction counts and distinct question IDs. A failure row is one model/question/seed observation, so repeated errors across seeds are **not independent questions**.

| Category | BM25 section-aware | E5 section-aware | Interpretation |
|---|---:|---:|---|
| Gold passage on same page but not rank 1 | 2 | 1 | The top chunk is a neighboring chunk on the correct PDF page. |
| Gold passage at ranks 2–5; top passage on a different page | 11 | 6 | Retrieval found the gold passage, but another passage ranked first. |
| Gold beyond rank 5; top passage from correct manual | 2 | 4 | The right document was reached, but the passage was missed. |
| Gold beyond rank 5; top passage from another manual | 4 | 8 | Source selection failed at rank 1 and gold was outside top 5. |

These are **exact gold-ID** retrieval categories, not judgments that every alternative passage is useless. For refusal, `RQ003` and `RQ016` are false refusals; `RQ019` is a missed refusal because a static manual cannot provide the current measured cargo weight of a personal vehicle even though it matches cargo-weight terms.

On the classifier test set, TF-IDF made **37 error predictions across three seeds** (13 distinct question IDs), and BERT made **31** (14 distinct IDs). Frequent TF-IDF confusions include controls/driving → maintenance/service (6 predictions from `RQ063`, `RQ076`) and maintenance/service → warnings/troubleshooting (6 predictions from `RQ118`, `RQ127`). BERT also predicts warnings/troubleshooting for `RQ118` and `RQ127` in five of six seed/question combinations. Those two questions ask about an ABS warning while labeled maintenance/service, so their intent labels warrant a manual check before treating these as pure model failures. The catalog does not change any approved question or label.
