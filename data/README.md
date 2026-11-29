# Week 1 data workflow

`sources.csv` contains **39 PDF or DOCX candidates**, not an approved or ingested corpus. All HTML entries were removed. Eight additional candidates (VT109–VT116) were found in the latest search; the request for 30 additional sources remains open. The project brief requires at least 30 accepted documents or long pages, so review and replace any rejected or duplicate candidates before counting the corpus. Several exchange guides are from older academic years and must not be used as current rules without checking against newer documents. Each row needs a source check, an English content check, and a rights entry in `rights_review.csv`. Public access alone does not establish reuse rights. Keep the original URL and the retrieval date when ingesting. Several documents change by academic year; retain a dated snapshot identifier.

`passages.csv` holds cleaned text with stable IDs and a section or page reference. Compare fixed-size overlapping chunks and section-aware chunks using separate `chunk_strategy` values. Do not count a document twice because it has multiple chunks.

`questions.csv` is intentionally empty. The assignment requires the student to write realistic questions and record the author. Write 60 retrieval evaluation questions during Week 1; assign 30 to `retrieval_tune` and 30 to `retrieval_final`. Across both halves include at least 10 unanswerable questions and 10 paraphrases. For unanswerable questions leave `gold_passage_id` blank and set `answerable` to `false`. Do not use the final half to choose models or thresholds.

For the later intent classifier, split by `source_id` into train, validation, and test, because this is a solo project and every question has the same author. Keep those splits distinct from the retrieval evaluation split; add a separate `intent_split` column when preparing classifier data.

An independent second labeler for 20 gold passages is required by the brief. Record their labels separately; a self-review does not count as independent agreement. Confirm the solo arrangement with the instructor.

