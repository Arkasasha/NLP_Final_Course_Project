# Vehicle owner manuals

[manuals.csv](../manuals.csv) maps the 60 review-list numbers to model years, source URLs and filenames. Each `file_stem` has a PDF and a UTF-8 TXT in [manuals](manuals/). Search the TXT for `===== PDF page 265 =====` to open the corresponding physical page in a PDF viewer. The page number printed inside the manual may differ.

[comparison.pdf](comparison.pdf) shows one original page alongside its extracted text for each manual, in list order. [extraction-audit.csv](../extraction-audit.csv) lists every page without extractable text and three comparison pages per manual. Sample selection covers running text, a page with an image, and a page with numbers and units.

The TXT preserves all 32,622 page boundaries. There is some native text on 32,474 pages. A header or a caption counts as text. No OCR was applied.

For each sampled page, the audit compares the TXT against an independent extraction with pypdf. Coverage counts occurrences of lowercase letter and number tokens found in both readings, divided by the number in the pypdf reading. Differences can come from ligatures, line breaks or production stamps. The score does not measure reading order, table structure or the meaning of pictures.

## What the comparison shows

[page-review.csv](../page-review.csv) records the reviewer's findings for the 60 pages shown in the comparison. Each row links to the original PDF at the reviewed page. Use the rating when choosing evidence for a question about that page.

| Rating | Pages | Using the extracted text |
|---|---:|---|
| Red | 19 | A symbol, action, or relationship between values is missing. Check the original before using the affected detail as an answer. |
| Yellow | 29 | Some details remain usable. Use a passage only if it explicitly supports the answer, and refer to the PDF for the missing detail. |
| Green | 12 | The reviewer could recover the information described in the note from the TXT. |

These ratings describe one sampled page per manual. For example, the review of the Cadillac Escalade concerns the maintenance schedule on PDF page 429.

- Mazda MX-5 Miata, PDF page 265. All six climate control labels survive. The diagram shows which physical control each label points to.
- Nissan ARIYA, PDF page 328. The screen adjustment procedure survives, but two button icons appear as gaps between quotation marks.
- Mazda CX-30, PDF page 593. The fluid capacities survive. Determining which market a value belongs to can require consulting the column headings and merged cells in the original.
- Ford Super Duty, PDF page 357. The warnings and captions survive. The original drawing shows the exact anchor locations.

The initial Mazda3 TXT was extracted with pypdf. The other 59 were extracted with PyMuPDF. To extract missing TXT files and rebuild the comparison from the local PDFs, install PyMuPDF and pypdf, then run these commands from the repository root.

```console
python scripts/extract_manuals.py
python scripts/compare_manuals.py
```

## Clean text for search

The [clean_txts directory](clean_txts/) contains one UTF-8 TXT per original PDF. The TXT files in [manuals](manuals/) are the initial extractions used for comparison. Regenerate the clean copies with `python scripts/clean_manuals.py` from the repository root with PyMuPDF installed.

Each physical page starts with `===== PDF page N =====`, including pages with no text. Each paragraph or list item occupies one line. `##` marks a detected heading. `[[Section]]` records a change in the running section title and applies until the next change. The cleaner uses page coordinates, font sizes and known publisher formats to distinguish running headers, printed page numbers and illustration IDs from body text. It joins soft line wraps and uses words found elsewhere in the source TXT when repairing wrap hyphens. Diagram-only steps and table relationships still require the original PDF.
