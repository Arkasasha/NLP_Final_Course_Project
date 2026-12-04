# English question preprocessing experiment

## Hypothesis

For short English questions about vehicle manuals, **keeping common English words** (including *how*, *when*, and *what*) will improve intent classification compared with removing them. These words may help distinguish the kind of information a question requests.

## Controlled comparison

Both runs use the same `data/classifier_questions.csv` document-grouped split: 177 training questions and 38 validation questions. The 35 held-out test questions are not used. Both runs use lowercase word unigrams and multinomial Naive Bayes with Laplace smoothing (`alpha=1`). The only changed choice is whether the explicit stopword list in `scripts/compare_preprocessing.py` is removed. All vocabulary and model counts are learned from training questions only. Metric: validation macro F1 across the seven intents, with accuracy as a secondary metric.

| Preprocessing | Validation accuracy | Validation macro F1 |
|---|---:|---:|
| Keep stopwords | 0.6842 | 0.6559 |
| Remove stopwords | 0.7105 | 0.6976 |

The hypothesis was **not supported** on this validation split. Removing stopwords improved macro F1 by 0.0417 and accuracy by 0.0263 (one additional correct question). Gains varied by intent: comfort/access improved from 0.5000 to 0.8000, while warnings/troubleshooting fell from 0.8889 to 0.6667. The detailed category F1 values are in `preprocessing_comparison.csv`.

This is a small validation set with AI-drafted questions. The comparison supports a provisional choice of stopword removal for the next classifier experiment, but it does not establish a general result or a final test score. The source-linked questions still need the planned human review. Re-run `.venv\Scripts\python.exe scripts\compare_preprocessing.py` after revising the labels or questions.
