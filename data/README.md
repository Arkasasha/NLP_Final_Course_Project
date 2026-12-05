# Week 1 data workflow
`passages.csv` holds cleaned text with stable IDs and a section or page reference. Compare fixed-size overlapping chunks and section-aware chunks using separate `chunk_strategy` values. Do not count a document twice because it has multiple chunks.

`questions.csv` contains 250 AI-drafted, student-reviewed questions, with at least 35 per intent. The first 60 preserve the retrieval worksheet: 30 `retrieval_tune` and 30 reserved `retrieval_final`, including 10 unanswerable questions and 10 deliberate paraphrases required by the brief. The additional 190 use `split=intent_pool` and are linked to a source PDF page and gold passages for both chunking strategies. Those 190 questions have distinct, passage-specific targets recorded in `question_revisions.tsv`. The CSV deliberately has no author column. Student review does not change AI authorship if the assignment specifically requires student-written questions. Do not use the final retrieval split to choose models or thresholds.

For the intent classifier, split by `source_id` into train, validation, and test. Keep those splits distinct from the retrieval evaluation split.

## Intent classifier split

Run `.venv\Scripts\python.exe scripts\split_classifier.py` to regenerate `classifier_questions.csv` from `questions.csv`. It adds `classifier_split` while retaining the separate retrieval `split` column. All questions from a given source manual stay together. The deterministic seed is 42. The current split has 177 train questions from 39 manuals, 38 validation questions from 8 manuals, and 35 held-out test questions from 8 manuals. Five of the 60 collected manuals have no questions and therefore do not appear in these counts. Each of the seven intents appears in every split; counts are in `../results/classifier_category_counts.csv`.

`../results/classifier_cross_split_near_duplicates.csv` checks same-intent question pairs across splits with character similarity of at least 0.85. It now has zero data rows after the 190 new questions were rewritten from their evidence passages. The original 10 deliberate paraphrases remain in the retrieval evaluation set. Similarity screening cannot establish that every question is semantically distinct. The student has reviewed the 250 questions.

## Preprocessing comparison

`../results/final_evaluation.md` records an English-language hypothesis and a controlled stopword comparison using only classifier training and validation questions. Regenerate its category scores with `.venv\Scripts\python.exe scripts\compare_preprocessing.py`; the held-out classifier test split was not used for preprocessing selection.

## Dense retrieval comparison

`../results/final_evaluation.md` compares multilingual E5 small with the BM25 baseline on the same retrieval-tuning questions and both full passage corpora. The encoder uses the model-required `query: ` and `passage: ` prefixes. The final retrieval split was evaluated once after tuning.

## Intent classifier comparison

`../results/final_evaluation.md` compares TF-IDF plus logistic regression with a small fine-tuned BERT model on the 250-question document-grouped dataset. Both methods use three seeds and the same train, validation, and held-out test rows. The test set has now been evaluated; do not use its scores to change training settings.

## Experiment log and failure analysis

`../results/experiment_log.md` summarizes settings, seeds, metrics, and runtime across completed experiments. `../results/failure_catalog.csv` records categorized retrieval, refusal, and classifier errors with stable question IDs. Regenerate the log and catalog from saved outputs with `.venv\Scripts\python.exe scripts\build_experiment_log.py`.

An independent second labeler for 20 gold passages is required by the brief. Record their labels separately; a self-review does not count as independent agreement. Confirm the solo arrangement with the instructor.



## Cleaned automotive pages

Run `.venv\Scripts\python.exe scripts\clean_manuals.py` from the repository root to regenerate `data/cleaned_pages.csv` from the 60 raw TXT files. The script does not change the raw PDF or TXT files. Each row has a stable `M###-P####` page ID, a physical PDF page number, and a source URL ending in `#page=N`. It repairs common encoding artifacts and whitespace, removes repeated page-edge furniture and production lines, and joins only clear line-break hyphenation. Headings, warnings, lists, and table line breaks remain. The `section` field is blank because section detection has not been validated; use the PDF page as the citation. An `unreviewed` page with `needs_pdf_review=false` has not been verified. Consult the PDF for diagrams, control positions, and table relationships.

## Automotive chunking

Run `.venv\Scripts\python.exe scripts\chunk_manuals.py` from the repository root. This reads `cleaned_pages.csv` and writes `passages_fixed.csv` and `passages_section.csv`; the older header-only `passages.csv` is a template and is not used. Both outputs include stable `M###-P####-F/S###` passage IDs, manual IDs, model/year, PDF page, source URL, page ID, and strategy. Passage IDs are reproducible for unchanged input and settings; changing the input or settings can change sequence numbers, so freeze the files before labeling questions.

The fixed strategy uses up to 240 whitespace-delimited words per passage with 40 words of overlap, staying within each PDF page. The section-aware strategy detects short heading-like lines, keeps the headings in the passage text, merges short neighboring sections, and caps each passage at 300 words. It also stays within each PDF page for unambiguous citations. Headings are heuristic because the extracted TXT has no reliable font/heading metadata; spot-check them against the original PDFs. Empty extracted pages yield no passages. Both strategies cover all 32,453 nonempty cleaned pages from all 60 manuals. Evaluate retrieval on the same questions, separately for each strategy.


## Retrieval evaluation worksheet

`retrieval_question_worksheet.csv` now contains 60 AI-authored draft questions: 30 `retrieval_tune`, 30 `retrieval_final`, 10 unanswerable, and 10 paraphrases. It is balanced across the seven agreed automotive intents. The 50 answerable rows have a gold PDF page plus a passage ID from each of `passages_fixed.csv` and `passages_section.csv`; each evidence phrase was checked against both passage sets and the original PDF text. The 10 unanswerable rows have blank gold fields because they ask for live or personal vehicle information absent from static manuals. Paraphrases link to an answerable question in the same split. These drafts do not satisfy the project plan requirement for student-written evaluation questions: rewrite and verify them yourself before claiming that requirement is met. Freeze the final split before choosing retrieval settings; do not use final questions for tuning.
