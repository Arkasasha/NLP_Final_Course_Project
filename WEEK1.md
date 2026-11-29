# Week 1: solo execution plan

Working assumption: English-language VILNIUS TECH student policies and guidance. Confirm the scope with the instructor if the course expects another institution or language.

## Days 1-3

1. Review all 30 candidates in `data/sources.csv`. Remove duplicates, outdated versions, short index pages, and pages that are not substantially English. Replace rejected rows with other long public pages or documents.
2. Fill `data/rights_review.csv` for every accepted source. The university's public pages do not automatically grant redistribution rights. Record the exact licence, permission, or instructor-approved coursework basis before committing full copied text to a public repository.
3. Set the intent categories: admissions, studies, exams and credits, fees, scholarships, housing, exchange, and student support and appeals. Adjust the list after seeing the accepted corpus; ensure 6-10 categories and at least 20 questions per category in the final dataset.
4. Download or save approved source files with their retrieval date. Extract text, remove repeated navigation, headers and footers, and preserve page or section and URL.
5. Write at least 60 original questions in your own words, recording yourself as author. Do not ask an AI tool to create the evaluation questions.

## Days 4-7

6. Build fixed-length overlapping and section-aware chunks. Save stable passage IDs and inspect a sample from each source for broken sentences and missing references.
7. Label 60 retrieval questions with gold passages: 30 tuning and 30 final. Include at least 10 unanswerable questions and 10 paraphrases, spread across both halves. Freeze the final half.
8. Ask a classmate to independently relabel 20 questions if possible. Record agreement and adjudication; ask the instructor how to handle this requirement if no second labeler is available.
9. Implement and run a TF-IDF or BM25 baseline on the tuning half. Compare both chunking strategies using Recall@1, @3, @5, and MRR. Keep the configuration and runtime in an experiment log.

## Week 1 checkpoint evidence

- 30 accepted sources with reuse notes
- Clean passages with source and page or section references
- Two chunking outputs
- 60 authored, labeled evaluation questions and frozen split
- Independent label agreement, if available
- Keyword retrieval metrics on the 30 tuning questions

Do not report candidate counts as accepted corpus counts, or claim baseline metrics before the text and labels exist.
