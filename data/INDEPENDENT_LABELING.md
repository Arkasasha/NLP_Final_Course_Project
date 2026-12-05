# Blind second-labeler worksheet

`independent_labeling_20.csv` contains 20 **different** answerable evaluation questions that were not in the earlier reviewed set. It includes 10 tuning and 10 final questions. Gold passage IDs, earlier labels, and model predictions are omitted.

For a genuinely independent second label, Oleksandr should use only this worksheet, the linked source PDFs, and `passages_section.csv`. For each question, find the PDF page that answers it, select the best passage on that page, and fill `independent_page`, `independent_passage_id`, `evidence_quote`, and `annotator`. He should not inspect `retrieval_question_worksheet.csv`, prior agreement files, or model predictions until all 20 selections are complete. If a question is ambiguous, explain it in `label_notes`.

After saving all 20 rows, run:

```powershell
python -m scripts.score_label_agreement --sheet data/independent_labeling_20.csv --procedure independent_blind
```

This creates `independent_labeling_20_agreement.json` and `independent_labeling_20_disagreements.csv`. Review each disagreement against the PDF and record the selected passage and reason in the two adjudication columns. Do not regenerate the blank worksheet after it has been filled; `python -m scripts.prepare_independent_labeling` overwrites it.

The earlier `labeling_20.csv` is a review of proposed labels and its 18/20 agreement must not be reported as blind independent agreement. An AI-assisted pass over this second set is separately stored in `assistant_labeling_20.csv` with 19/20 exact-ID agreement. It also must not be reported as human independent agreement. Some questions in the two sets paraphrase the same evidence, so the sets are not independent evaluation samples.
