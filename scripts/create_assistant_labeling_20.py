"""Write an AI-assisted evidence pass for the second 20-question worksheet.

This is not a human or blind independent annotation. Preserve the blank
worksheet for a human participant if the course requirement is pursued.
"""

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHOICES = {
    "RQ029": ("M020-P0244-S001", "automatically turned off after 30 minutes", ""),
    "RQ003": ("M001-P0208-S001", "the washer fluid is sprayed and the wiper operates", ""),
    "RQ025": ("M020-P0252-S001", "The wireless charger is located in the center console box", ""),
    "RQ013": ("M001-P0505-S001", "wait at least 5 minutes for the oil to return to the oil pan", ""),
    "RQ008": ("M014-P0386-S001", "a graphic with lane markings appears in the instrument cluster display", ""),
    "RQ017": ("M001-P0468-S001", "stop the vehicle in a safe place and stop the engine", ""),
    "RQ030": ("M001-P0211-S001", "The mirror defoggers operate in conjunction with the rear window defogger", ""),
    "RQ005": ("M014-P0188-S001", "Remote start can only be extended once", ""),
    "RQ026": ("M014-P0094-S001", "through a paired and connected Bluetooth® enabled phone", ""),
    "RQ014": ("M016-P0531-S001", "every 5,000 miles (8,000 km) for vehicles equipped with the 2.5L", ""),
    "RQ059": ("M023-P0198-S001", "The heated seats will retain the current settings even if the engine is restarted", ""),
    "RQ033": ("M023-P0259-S001", "Within 5 seconds press and hold the button", ""),
    "RQ055": ("M035-P0169-S002", "Up to 10 devices can be paired to the Bluetooth system", ""),
    "RQ041": ("M035-P0391-S002", "Tires are rotated to achieve a more uniform wear for all tires", ""),
    "RQ036": ("M013-P0314-S001", "1. Alert. 2. Brake Support. 3. Automatic Emergency Braking", ""),
    "RQ051": ("M004-P0145-S001", "Do not go faster than 50 km/h (30 mph) or the chain manufacturer's recommended limit, whichever is lower", "The AWD section on PDF page 276 gives 30 km/h (19 mph); the question does not specify drivetrain."),
    "RQ046": ("M023-P0123-S001", "The low tire pressure warning light warns of low tire pressure or indicates that the TPMS is not functioning properly", ""),
    "RQ034": ("M004-P0236-S001", "If the headlight switch and the windshield wiper switch are in AUTO", ""),
    "RQ042": ("M004-P0489-S001", "If any do apply, follow Schedule 2", "Schedule 1 applies without listed severe conditions; Schedule 2 applies if any do, with additional country and flexible-oil rules."),
    "RQ037": ("M043-P0321-S002", "does not relieve you of your responsibility to drive with due care and attention", ""),
}


def main() -> None:
    with (ROOT / "data/independent_labeling_20.csv").open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    if set(CHOICES) != {row["question_id"] for row in rows}:
        raise ValueError("The worksheet question IDs changed")
    wanted = {choice[0] for choice in CHOICES.values()}
    with (ROOT / "data/passages_section.csv").open(newline="", encoding="utf-8-sig") as file:
        passages = {row["passage_id"]: row for row in csv.DictReader(file) if row["passage_id"] in wanted}
    if set(passages) != wanted:
        raise ValueError("A selected passage does not exist")
    for row in rows:
        passage_id, quote, notes = CHOICES[row["question_id"]]
        passage = passages[passage_id]
        if int(row["source_id"]) != int(passage["source_id"]) or quote not in re.sub(r"\s+", " ", passage["text"]):
            raise ValueError(f"Source or quote mismatch for {row['question_id']}")
        row.update(independent_page=passage["page"], independent_passage_id=passage_id,
                   evidence_quote=quote, annotator="AI assistant (Oleksandr-approved assistance)", label_notes=notes)
    with (ROOT / "data/assistant_labeling_20.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print("Wrote 20 AI-assisted labels; human worksheet preserved")


if __name__ == "__main__":
    main()
