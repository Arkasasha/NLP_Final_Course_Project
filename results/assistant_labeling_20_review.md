# AI-assisted review of a second 20-question set

**AI assistance:** The second 20-question labeling pass was performed by an AI assistant with Oleksandr Buhrii's consent.

At the project team's request, an AI assistant selected evidence passages for 20 additional evaluation questions using the section corpus and corresponding local source PDFs. The output is `../data/assistant_labeling_20.csv`. Oleksandr approved use of AI assistance but did not personally produce or separately review these new 20 passage choices in this record. The original worksheet `../data/independent_labeling_20.csv` remains blank for a human blind pass.

The assistant's choices match **19/20 original gold passage IDs (95%)** and **19/20 gold pages (95%)**. This is AI-versus-gold agreement, not independent human inter-annotator agreement. Most questions in this second set are paraphrases or near parallels of questions from the earlier reviewed set, so the two 20-question comparisons are not independent samples and their percentages should not be pooled as a reliability estimate.

The one exact-ID disagreement is **RQ042**. The frozen gold `M004-P0148-S001` (Mazda CX-5 PDF page 148) explicitly says to change engine oil and filter according to Scheduled Maintenance. The assistant chose `M004-P0489-S001` (page 489), which explains when Schedule 1 or Schedule 2 applies. Both support a useful answer. The original gold remains the canonical label for the frozen evaluation; the second passage is recorded as valid additional evidence in `../data/assistant_labeling_20_disagreements.csv`. No original gold or final evaluation output was changed.

RQ051 repeats the snow-chain speed ambiguity already noted for RQ050: the general section gives 50 km/h (30 mph) or the chain maker's lower limit, while the AWD section gives 30 km/h (19 mph). The question does not specify drivetrain.
