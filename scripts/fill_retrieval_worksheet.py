"""Populate the 60-row worksheet with explicitly AI-authored draft questions.

Each answerable question is checked against an evidence phrase in both chunk sets.
These drafts do not satisfy a requirement for student-written evaluation questions.
"""

import csv
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSHEET = ROOT / "data" / "retrieval_question_worksheet.csv"


def item(source, page, evidence, question):
    return source, page, evidence, question


FACTS = {
    3: item(1, 208, "washer fluid is sprayed and the wiper operates", "What happens when I use the rear washer on a 2024 Mazda3?"),
    4: item(31, 119, "exterior lamp control is on the instrument panel to the left of the steering column", "Where is the exterior lamp control in a 2024 Chevrolet Blazer?"),
    5: item(14, 188, "Remote start can only be extended once", "How many times can I extend a remote start on a 2024 Ford F-150?"),
    8: item(14, 386, "graphic with lane markings appears in the instrument cluster display", "What appears on the 2024 Ford F-150 display when lane keeping is switched on?"),
    9: item(31, 120, "only activates the high beams when driving over 40 km/h (25 mph)", "Above what speed can IntelliBeam activate high beams in a 2024 Chevrolet Blazer?"),
    10: item(16, 122, "the alert is displayed and the horn sounds", "What does the Horn & Alert Rear Door Alert setting do in a 2024 Nissan Altima?"),
    13: item(1, 505, "wait at least 5 minutes for the oil to return to the oil pan", "How long should I wait after switching off a 2024 Mazda3 engine before checking its oil?"),
    14: item(16, 531, "every 5,000 miles (8,000 km) for vehicles equipped with the 2.5L", "At what distance does Nissan recommend rotating the tires on a 2024 Altima with the 2.5L engine?"),
    17: item(1, 468, "stop the vehicle in a safe place and stop the engine", "What should I do first if the engine oil warning light comes on while driving a 2024 Mazda3?"),
    18: item(31, 108, "one or more of the tires are significantly underinflated", "What does a steady tire pressure light mean in a 2024 Chevrolet Blazer?"),
    21: item(1, 505, "Use SAE 0W-20 engine oil", "Which engine oil viscosity is specified for the U.S./Canada 2024 Mazda3 SKYACTIV-G 2.5?"),
    22: item(14, 429, "10-15% of the loaded trailer weight", "What tongue-weight range does the 2024 Ford F-150 manual recommend as a share of loaded trailer weight?"),
    23: item(31, 154, "up to 10 Bluetooth devices", "How many Bluetooth devices can a 2024 Chevrolet Blazer pair?"),
    24: item(31, 155, "pairing process is disabled when the vehicle is moving", "Can I pair a new Bluetooth phone while a 2024 Chevrolet Blazer is moving?"),
    25: item(20, 252, "wireless charger is located in the center console box", "Where is the wireless phone charger in a 2024 Nissan ARIYA?"),
    26: item(14, 94, "paired and connected Bluetooth", "What phone connection does 911 Assist use in a 2024 Ford F-150?"),
    27: item(14, 188, "heated seats turn on during cold weather", "When do the 2024 Ford F-150 heated seats turn on if their remote-start setting is Auto?"),
    28: item(31, 42, "automatically be lowered after approximately 30 minutes", "What may happen after a 2024 Chevrolet Blazer heated seat stays on high for about 30 minutes?"),
    29: item(20, 244, "automatically turned off after 30 minutes", "After how long does the 2024 Nissan ARIYA heated steering wheel switch off automatically?"),
    30: item(1, 211, "mirror defoggers operate in conjunction with the rear window defogger", "Which defogger operates together with the mirror defoggers in a 2024 Mazda3?"),
    31: item(4, 240, "ignition must be switched ON to use the wipers", "What ignition state is needed to operate the windshield wipers on a 2024 Mazda CX-5?"),
    32: item(13, 265, "Press the toggle button upward or downward to set the current speed", "How do I set the current cruise-control speed in a 2024 Ford Ranger?"),
    33: item(23, 259, "Within 5 seconds press and hold the button until the turn signal lights flash", "After locking a 2024 Nissan Pathfinder, how soon must I hold the remote-start button?"),
    34: item(4, 236, "headlight switch and the windshield wiper switch are in AUTO", "Which two switches must be in AUTO for the 2024 Mazda CX-5 headlights to respond to sustained auto-wiper operation?"),
    35: item(23, 53, "all pre-teens and children be restrained in the rear seat", "Where does Nissan recommend seating pre-teens and children in a 2024 Pathfinder?"),
    36: item(13, 314, "Alert. 2. Brake Support. 3. Automatic Emergency Braking", "What three levels of assistance can Pre-Collision Assist provide in a 2024 Ford Ranger?"),
    37: item(43, 321, "does not relieve you of your responsibility to drive", "Does lane keeping in a 2024 Lincoln Aviator replace the driver's responsibility to steer carefully?"),
    38: item(4, 240, "Using radiator antifreeze as washer fluid is dangerous", "Why should radiator antifreeze not be used as windshield washer fluid in a 2024 Mazda CX-5?"),
    41: item(35, 391, "Tires are rotated to achieve a more uniform wear", "Why are tires rotated on a 2024 Chevrolet Silverado 1500?"),
    42: item(4, 148, "Change engine oil and filter according to Scheduled Maintenance", "Which schedule should determine when I change the engine oil and filter on a 2024 Mazda CX-5?"),
    43: item(13, 220, "brake fluid level is below the MIN mark or above the MAX mark", "What brake-fluid levels can affect the brake system in a 2024 Ford Ranger?"),
    46: item(23, 123, "warns of low tire pressure or indicates that the TPMS is not functioning properly", "What two conditions can trigger the low tire pressure warning light in a 2024 Nissan Pathfinder?"),
    47: item(35, 120, "malfunction has been detected and the vehicle may require service", "What does the check-engine light indicate if it stays on while a 2024 Silverado 1500 engine is running?"),
    48: item(43, 146, "temporarily turns off to protect itself from overheating", "Why might a 2024 Lincoln Aviator display 'AWD Temporarily Disabled'?"),
    51: item(4, 145, "Do not go faster than 50 km/h (30 mph)", "What speed limit does the 2024 Mazda CX-5 manual give when tire chains are fitted?"),
    52: item(4, 144, "Inflate snow tires 30 kPa", "How much above the door-label recommendation should snow tires be inflated on a 2024 Mazda CX-5?"),
    55: item(35, 169, "Up to 10 devices can be paired to the Bluetooth system", "What is the maximum number of paired Bluetooth devices in a 2024 Chevrolet Silverado 1500?"),
    56: item(43, 513, "Press the voice control button on the steering wheel and wait for the voice prompt", "How do I start a voice command in a 2024 Lincoln Aviator?"),
    59: item(23, 198, "heated seats will retain the current settings even if the engine is restarted", "Do the heated seats keep their setting after restarting a 2024 Nissan Pathfinder?"),
    60: item(43, 107, "use the heated steering wheel only when the engine is running", "When can I use the heated steering wheel in a 2024 Lincoln Aviator?"),
}

PARAPHRASES = {
    2: (3, "On my 2024 Mazda3, does using the rear washer also move the rear wiper?"),
    7: (8, "How does the 2024 F-150 instrument cluster show that lane keeping is enabled?"),
    12: (13, "Before reading the dipstick on my 2024 Mazda3, how long must the stopped engine sit?"),
    16: (17, "My 2024 Mazda3 oil-pressure warning illuminated on the road. What immediate action does the manual give?"),
    20: (21, "For a U.S./Canada 2024 Mazda3 with the 2.5L engine, what SAE oil grade should I use?"),
    40: (41, "What is the purpose of rotating the wheels and tires on a 2024 Silverado 1500?"),
    45: (46, "Could the 2024 Pathfinder low-tire-pressure lamp mean a TPMS fault as well as an underinflated tire?"),
    50: (51, "How fast may I drive a 2024 Mazda CX-5 with snow chains, according to its manual?"),
    54: (55, "How many phones or other Bluetooth devices can the 2024 Silverado 1500 remember?"),
    58: (59, "If I restart my 2024 Pathfinder, will its seat-heater setting be preserved?"),
}

UNANSWERABLE = {
    1: (1, "What cruise-control speed did I set on my 2024 Mazda3 yesterday?"),
    6: (14, "Did lane keeping intervene during my last drive in my 2024 Ford F-150?"),
    11: (16, "On what date was the oil last changed in my own 2024 Nissan Altima?"),
    15: (31, "Which diagnostic trouble code is currently stored in my 2024 Chevrolet Blazer?"),
    19: (14, "What is the current measured cargo weight in my 2024 Ford F-150?"),
    39: (4, "What was the odometer reading at my last 2024 Mazda CX-5 oil change?"),
    44: (23, "Which sensor is failing right now in my particular 2024 Nissan Pathfinder?"),
    49: (35, "What is the measured payload in my 2024 Silverado 1500 right now?"),
    53: (43, "Which phone is currently paired to my 2024 Lincoln Aviator?"),
    57: (4, "What cabin temperature is currently set in my 2024 Mazda CX-5?"),
}


def normalized(text):
    return " ".join(text.split()).casefold()


def index_passages(name, needed_pages):
    found = defaultdict(list)
    with (ROOT / "data" / f"passages_{name}.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["page_id"] in needed_pages:
                found[row["page_id"]].append(row)
    return found


def main():
    needed = {f"M{source:03d}-P{page:04d}" for source, page, _, _ in FACTS.values()}
    fixed = index_passages("fixed", needed)
    section = index_passages("section", needed)
    gold = {}
    for number, (source, page, evidence, _) in FACTS.items():
        page_id = f"M{source:03d}-P{page:04d}"
        matches = []
        for group in (fixed, section):
            choices = [r for r in group[page_id] if normalized(evidence) in normalized(r["text"])]
            if not choices:
                raise ValueError(f"Question RQ{number:03d}: evidence not found in both chunk sets: {evidence}")
            matches.append(choices[0]["passage_id"])
        gold[number] = (page_id, *matches)

    with WORKSHEET.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
        fields = list(rows[0])
    if len(rows) != 60 or len(FACTS) != 40 or len(PARAPHRASES) != 10 or len(UNANSWERABLE) != 10:
        raise ValueError("Unexpected worksheet or question counts")
    for row in rows:
        number = int(row["question_id"][2:])
        if number in FACTS:
            source, _, _, question = FACTS[number]
            row["question"] = question
            row["source_id"] = str(source)
            row["gold_page_id"], row["gold_fixed_passage_id"], row["gold_section_passage_id"] = gold[number]
        elif number in PARAPHRASES:
            base, question = PARAPHRASES[number]
            row["question"] = question
            row["source_id"] = str(FACTS[base][0])
            row["gold_page_id"], row["gold_fixed_passage_id"], row["gold_section_passage_id"] = gold[base]
            row["paraphrase_of"] = f"RQ{base:03d}"
        else:
            source, question = UNANSWERABLE[number]
            row["question"] = question
            row["source_id"] = str(source)
    temporary = WORKSHEET.with_suffix(".csv.part")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(WORKSHEET)
    print(f"Filled {len(rows)} AI-authored draft questions with {len(FACTS)} evidence anchors and {len(PARAPHRASES)} paraphrases")


if __name__ == "__main__":
    main()
