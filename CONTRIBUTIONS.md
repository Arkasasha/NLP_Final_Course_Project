# Contribution log and AI-assistant disclosure

This project has **two confirmed human authors: Maksym Khramtsov and Oleksandr Buhrii**. The requested “solo contribution log” does not describe the actual team. This log records only contributions supported by the available Git history or by explicit statements; the final division of work between the two authors still needs their confirmation.

| Person / account | Verified evidence | Attribution limit |
|---|---|---|
| Oleksandr Buhrii | Git commits `b19ee54`, `b8901e2`, `4bb1f3c`, `dd3627b`, `de65391`, and `4d88af9` cover the initial repository, source updates, classifier split work, and Task 16 API/experiment updates. | Git authorship shows the account that committed these changes; the exact share of manual work should be confirmed by Oleksandr. |
| Maksym Khramtsov | Confirmed as a project coauthor and owner of the computer used for the Task 22 CPU latency test (`results/cpu_latency_run.json`). | His complete task breakdown has not yet been provided. Do not equate computer ownership with authorship of every code or data artifact. |
| `GrAndezit` Git account | Commits `1a7f82b`, `070a44a`, and `7c98ac8` through `f9d7864` cover the manuals, cleaning, Tasks 17–22, and the handoff work. | The account's human identity has not been explicitly confirmed in this log. Several later commits include AI-assisted code and writing. |

## AI-assistant use

An AI coding assistant helped draft parts of the question set, write and revise Python scripts, build the FastAPI front end, analyze experiment outputs, review extractive answers, and prepare reports and documentation. The 250 questions were AI-drafted and subsequently reviewed by a student; this is disclosed in `DATA_CARD.md`. A project author manually checked and confirmed the 30 final answer ratings in `results/final_answer_ratings.csv`. The assistant's code, calculations, and prose should be reviewed by the human authors before submission; AI assistance must not be presented as independent human labeling or original student question writing.

## Items to complete before submission

1. Both authors should add a short dated account of the tasks they personally performed and reviewed, including any external notes or data work not visible in Git.
2. Confirm whether the `GrAndezit` Git identity belongs to Maksym Khramtsov, Oleksandr Buhrii, or another collaborator.
3. If an independent labeler checked 20 gold passages, attach the labels, agreement calculation, and resolved differences. None are currently documented.

This log does not invent an even 50/50 contribution split or claim that a Git commit alone proves who wrote every line.
