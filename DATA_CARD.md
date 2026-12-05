# Data card: automotive owner manuals and questions

## Scope and intended use

This project searches English-language owner manuals for vehicle controls, safety systems, maintenance, warnings, specifications, connectivity, and comfort features. It supports a course retrieval and classification experiment. It does not provide official manufacturer, repair, legal, or safety advice. Answers must be checked against the cited PDF and the exact vehicle configuration.

## Sources and collection

- `data/manuals.csv` lists **60** public owner-manual PDFs with model, year, filename, and original URL. The original PDFs and their initial extracted TXT files are retained under `data/automotive/manuals/`.
- `data/automotive/clean_txts/` contains 60 separately cleaned text files. `data/cleaned_pages.csv` contains **32,622** page rows with stable IDs and original PDF page links.
- `data/passages_fixed.csv` contains **55,144** fixed-overlap passages; `data/passages_section.csv` contains **51,542** section-aware passages. The active API uses the latter. The two sets are alternative views of the same 60 manuals, not 120 documents.
- `data/extraction-audit.csv`, `data/page-review.csv`, `data/automotive/comparison.pdf`, and `output/pdf/cleaned-manual-comparison.pdf` document extraction checks. One sampled page per manual was rated: **19 red, 29 yellow, 12 green**. Tables, diagrams, symbols, and spatial relationships can be lost even when text is readable.

These are public links, but public availability does **not** establish permission to redistribute full PDFs or extracted text. `data/rights_review.csv` currently has **no completed source rows**. Rights and coursework reuse therefore remain unverified; this must be resolved before claiming redistribution permission or publishing another copy of the corpus.

## Questions and labels

`data/questions.csv` has **250** questions across seven intents: five classes have 36 questions each and two have 35. The first 60 form the retrieval evaluation set: 30 tuning and 30 final questions, with 10 unanswerable questions and 10 deliberate paraphrases across the 60. The other 190 are an intent pool. Questions are linked to a source PDF page and gold passage IDs where answerable. The 10 unanswerable questions have blank gold passage fields because they ask for live or personal vehicle state unavailable in static manuals.

Maksym Khramtsov and Oleksandr Buhrii report that they jointly edited and approved the final wording of all 250 questions and the vehicle names. Their shared authorship is recorded per question in `data/question_authors.csv`; the original question CSV is unchanged to preserve the frozen evaluation inputs. An AI assistant helped search for candidate source materials and prepare preliminary question drafts, which both authors edited and approved. The final 30 answer ratings in `results/final_answer_ratings.csv` were checked and confirmed by a project author.

`data/classifier_questions.csv` assigns the 250 questions to **177 train, 38 validation, and 35 held-out test** by source document, using split seed 42. A source manual occurs in only one classifier split. Five collected manuals have no questions. `results/classifier_category_counts.csv` and `results/classifier_cross_split_near_duplicates.csv` record class counts and the automated near-duplicate screen. The screen does not prove semantic independence. `data/labeling_20.csv` records Oleksandr's review of 20 proposed labels: 18/20 match the original passage IDs, and both disagreements have evidence-based resolutions in `results/labeling_20_review.md`. A separate AI-assisted pass over 20 additional question IDs matched 19/20, with details in `results/assistant_labeling_20_review.md`. These are reviews and AI-assisted labels, not the independent blind human relabeling requested by the brief.

## Processing and identifiers

The original PDF page number is preserved in each `M###-P####` page ID and PDF link. `scripts/clean_manuals.py` produces page-marked cleaned TXT from PDFs; `scripts/clean_pages.py` builds the page CSV from initial extracted TXT; `scripts/chunk_manuals.py` creates the two passage strategies. Chunk IDs are deterministic for unchanged input and settings, but rebuilding from changed text can shift IDs and invalidate gold labels. See `data/README.md` for field definitions and [README.md](README.md) for commands.

## Limitations and maintenance

The corpus is English and vehicle-specific. A model/year named in a question can still be confused with a similar manual. The sample of five unanswerable questions per retrieval half is small. PDF text extraction may omit the meaning of icons and tables; source PDF inspection is necessary for safety-critical details. The current passage CSV hashes differ from the hashes of the earlier dense tuning run; see `results/final_evaluation.md` before comparing those numbers. New sources or revised text require rights review, re-cleaning, re-chunking, gold-label verification, and a new evaluation plan.
