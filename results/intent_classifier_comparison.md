# Intent classification on 250 reviewed questions

## Data and models

The seven-class dataset has 250 questions. The existing document-grouped split assigns 177 questions from 39 manuals to training, 38 from 8 manuals to validation, and 35 from 8 manuals to held-out test. Each manual appears in only one split. No author field is used. Questions were reviewed by the student; the training labels and links come from `data/classifier_questions.csv`.

Both methods were trained with seeds **13, 42, and 87** on the same training rows and evaluated on the same validation and test rows.

- **TF-IDF + logistic regression:** lowercased word unigrams and bigrams, English stopwords removed (the choice favored by step 11), sublinear term frequency, `C=1`, SAGA solver, maximum 5,000 iterations.
- **Small fine-tuned transformer:** Google's [two-layer BERT miniature](https://huggingface.co/google/bert_uncased_L-2_H-128_A-2), revision `30b0a37ccaaa32f332884b96992754e246e48c5f`, with about 4.39 million parameters. It uses 96-token inputs, a newly initialized seven-class head, 20 epochs, batch size 16, AdamW, learning rate `3e-4`, and weight decay 0.01.

The initial six-epoch transformer pilot barely lowered training loss and performed poorly on validation. The final twenty-epoch setting was chosen before the held-out test run; no settings were changed after inspecting test predictions. The test set was evaluated once with the six saved final checkpoints.

## Results

Mean ± population standard deviation over three seeds:

| Model | Validation macro F1 | Validation accuracy | Test macro F1 | Test accuracy |
|---|---:|---:|---:|---:|
| TF-IDF + logistic regression | **0.701 ± 0.025** | **0.711 ± 0.021** | 0.631 ± 0.015 | 0.648 ± 0.013 |
| Fine-tuned BERT miniature | 0.672 ± 0.041 | 0.684 ± 0.037 | **0.687 ± 0.036** | **0.705 ± 0.036** |

Macro F1 by seed:

| Seed | TF-IDF validation | BERT validation | TF-IDF test | BERT test |
|---:|---:|---:|---:|---:|
| 13 | 0.702 | 0.614 | 0.611 | 0.686 |
| 42 | 0.669 | 0.701 | 0.642 | 0.644 |
| 87 | 0.731 | 0.700 | 0.642 | 0.733 |

The methods are close on validation. The transformer has a higher mean test macro F1 by **0.056**, while TF-IDF was ahead on validation by **0.029**. With only 35 test questions and three seeds, this is a descriptive comparison rather than evidence of a reliable general advantage. The transformer also fits the small training set closely, so its generalization should be interpreted cautiously.

## Reproduction and files

Run `.venv\Scripts\python.exe scripts\train_intent_classifiers.py --model tfidf`, then `--model transformer`, then `--model summary`. The `--model test` command evaluates the saved checkpoints on the held-out set. The model weights are saved under the ignored `models/` directory. Run settings are recorded in `intent_classifier_run.json`; per-seed metrics, per-category F1, and question-level predictions are in the corresponding `intent_*_validation_*.csv` and `intent_*_test_*.csv` files. Aggregate tables are `intent_classifier_validation_summary.csv` and `intent_classifier_test_summary.csv`.
