# Review and resolution of 20 passage labels

Oleksandr reviewed and assessed 20 proposed passage labels. The first-pass choices were prepared with AI assistance, then compared with the original gold IDs. This was a review of proposed labels, not blind independent labeling. The original agreement was **18/20 exact passages (90%)** and **18/20 pages (90%)**; the two disagreements have evidence-based resolutions in `../data/labeling_20_disagreements.csv`. These are reviewed-label figures, not independent human inter-annotator agreement.

| Question | Proposed passage | Original gold | Resolution |
|---|---|---|---|
| RQ058 | M023-P0197-S002 | M023-P0198-S001 | Keep the original gold on PDF page 198: it explicitly addresses *heated seats* and says settings persist after restart. Page 197 addresses *climate-controlled seats* and is less precise for this question. |
| RQ045 | M023-P0327-S003 | M023-P0123-S001 | Keep the original gold on PDF page 123 as the canonical passage: it directly describes both meanings of the low-tire-pressure light. PDF page 327 also provides valid supporting evidence, so this exact-ID disagreement is not a wrong answer. |

The resolutions above were derived by checking the local Pathfinder PDF and section-passage text. The project team has not separately confirmed these two specific adjudications. The original gold labels and frozen evaluation outputs were not changed. `../data/labeling_20.csv` contains the reviewed proposed labels, and `../data/labeling_20_agreement.json` contains the recomputed counts.

RQ050 remains an evaluation-question ambiguity: the manual's general snow-chain section gives 50 km/h (30 mph), while its AWD section gives 30 km/h (19 mph). The question does not specify drivetrain. Clarify that condition when interpreting the result; do not silently rewrite the frozen evaluation question.
