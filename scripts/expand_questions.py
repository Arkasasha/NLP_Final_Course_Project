"""Create a reviewable 250-question automotive draft from the 60-row worksheet.

New questions are deterministic, section-guided AI drafts for human review.
They are not a substitute for student-written questions if the brief requires that.
Existing retrieval tuning/final questions and their gold IDs are preserved.
"""

import argparse
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUT = DATA / "questions.csv"
FIELDS = ["question_id", "question", "intent", "source_id", "gold_page_id",
          "gold_fixed_passage_id", "gold_section_passage_id", "answerable",
          "paraphrase", "paraphrase_of", "split", "source_url"]

PASSAGE_REVISIONS = {
    "RQ135": "M037-P0232-S001",
    "RQ226": "M008-P0152-S001",
    "RQ227": "M023-P0200-S001",
    "RQ235": "M012-P0145-S001",
    "RQ244": "M013-P0151-S001",
}


def rule(pattern, question, signal):
    return re.compile(pattern, re.I), question, re.compile(signal, re.I)


RULES = {
    "controls_driving": [
        rule(r"windshield wiper", "How are the windshield wipers operated in the {vehicle}?", r"press|switch|turn|pull|wipe"),
        rule(r"cruise control", "How do you set a cruise-control speed in the {vehicle}?", r"press|set|switch|speed"),
        rule(r"remote start", "What steps does the manual give for remote-starting the {vehicle}?", r"press|hold|start|button"),
        rule(r"headlamp|headlight", "How are the headlights switched on in the {vehicle}?", r"switch|turn|lamp|light"),
        rule(r"parking brake", "How do you operate the parking brake in the {vehicle}?", r"press|pull|release|apply"),
        rule(r"turn signal", "How do you use the turn signals in the {vehicle}?", r"lever|switch|signal|turn"),
        rule(r"drive mode|driving mode", "How do you select a driving mode in the {vehicle}?", r"select|press|mode|switch"),
        rule(r"hazard warning", "How do you activate the hazard warning lights in the {vehicle}?", r"press|switch|button|light"),
        rule(r"tailgate|liftgate", "How is the tailgate or liftgate operated in the {vehicle}?", r"open|close|press|button"),
    ],
    "safety_driver_assistance": [
        rule(r"seat belt", "What seat-belt safety guidance does the {vehicle} manual give?", r"warning|should|must|wear|belt"),
        rule(r"child restraint", "How should a child restraint be secured in the {vehicle}?", r"seat|child|latch|belt"),
        rule(r"airbag|air bag", "What airbag precautions does the {vehicle} manual describe?", r"warning|do not|airbag|air bag"),
        rule(r"lane keep", "What limitation does the {vehicle} manual give for lane-keeping assistance?", r"warning|driver|system|lane"),
        rule(r"automatic emergency brak|pre-collision|forward collision", "How does collision-assistance braking work in the {vehicle}?", r"brake|collision|alert|warning"),
        rule(r"blind.spot", "What does the blind-spot system warn about in the {vehicle}?", r"vehicle|warning|alert|detect"),
        rule(r"rear cross.traffic", "What does rear cross-traffic alert detect in the {vehicle}?", r"traffic|vehicle|warn|alert"),
        rule(r"towing", "What towing safety advice does the {vehicle} manual give?", r"trailer|warning|load|brake"),
        rule(r"parking sensor|parking aid", "What limitations of the parking sensors are stated for the {vehicle}?", r"sensor|warning|detect|object"),
    ],
    "maintenance_service": [
        rule(r"engine oil", "How does the {vehicle} manual say to check or service the engine oil?", r"check|change|oil|level"),
        rule(r"tire rotation", "What tire-rotation instructions does the {vehicle} manual give?", r"rotate|rotation|tire|mile"),
        rule(r"coolant", "How should the coolant be checked or serviced in the {vehicle}?", r"check|coolant|level|add"),
        rule(r"brake fluid", "How is brake-fluid level checked in the {vehicle}?", r"fluid|level|reservoir|check"),
        rule(r"air filter", "When or how should the air filter be serviced in the {vehicle}?", r"replace|filter|check|change"),
        rule(r"battery", "What battery-maintenance guidance does the {vehicle} manual provide?", r"battery|check|charge|replace"),
        rule(r"wiper blade", "How are worn wiper blades handled in the {vehicle}?", r"replace|blade|wiper|inspect"),
        rule(r"tire inspection|tire care", "What tire-inspection steps does the {vehicle} manual recommend?", r"inspect|check|tire|wear"),
        rule(r"scheduled maintenance|maintenance schedule", "How does the {vehicle} manual describe its maintenance schedule?", r"maintenance|service|schedule|interval"),
    ],
    "warnings_troubleshooting": [
        rule(r"oil pressure.*warning|engine oil warning", "What should a driver do if the oil-pressure warning appears in the {vehicle}?", r"warning|light|stop|oil"),
        rule(r"tire pressure.*warning|low tire pressure", "What does the tire-pressure warning mean in the {vehicle}?", r"pressure|warning|light|tire"),
        rule(r"check engine|malfunction indicator", "What does the check-engine or malfunction light indicate in the {vehicle}?", r"light|malfunction|engine|service"),
        rule(r"brake.*warning", "What does the brake warning light indicate in the {vehicle}?", r"brake|light|warning|service"),
        rule(r"charging system|battery warning", "What should you check if the charging-system warning appears in the {vehicle}?", r"battery|charging|light|system"),
        rule(r"coolant.*temperature|engine overheating", "What action does the manual advise if the {vehicle} overheats?", r"temperature|coolant|overheat|stop"),
        rule(r"airbag.*warning|air bag.*warning", "What does an airbag warning light mean in the {vehicle}?", r"airbag|air bag|warning|light"),
        rule(r"ABS warning|anti.lock.*warning", "What does the ABS warning light mean in the {vehicle}?", r"ABS|brake|warning|light"),
        rule(r"door.ajar|door open warning", "What does a door-ajar warning indicate in the {vehicle}?", r"door|open|warning|light"),
    ],
    "specifications_capacities": [
        rule(r"fuel tank|fuel capacity", "What fuel-tank capacity is specified for the {vehicle}?", r"\b\d+(?:\.\d+)?\s*(?:gal|gallons|L\b|liters?)"),
        rule(r"tire pressure", "What tire-pressure value is specified for the {vehicle}?", r"\b\d+(?:\.\d+)?\s*(?:psi|kPa)\b"),
        rule(r"wheel nut|lug nut", "What wheel-nut torque is specified for the {vehicle}?", r"\b\d+\s*(?:lb[- ]?ft|N.?m)\b"),
        rule(r"towing capacity|trailer weight", "What towing-capacity figures are listed for the {vehicle}?", r"\b\d[\d ,]*(?:lb|kg)\b"),
        rule(r"engine oil.*spec|recommended oil", "What engine-oil viscosity does the {vehicle} manual recommend?", r"\b(?:SAE\s*)?\d+W[- ]\d+\b"),
        rule(r"fluid capacit", "What fluid capacities are specified for the {vehicle}?", r"\b\d+(?:\.\d+)?\s*(?:qt|quarts?|L\b|liters?)"),
        rule(r"dimension|vehicle length", "What vehicle dimensions are listed for the {vehicle}?", r"\b\d[\d,.]*\s*(?:mm|in\b|inches)"),
        rule(r"battery.*spec|battery capacity", "What battery capacity is specified for the {vehicle}?", r"\b\d+(?:\.\d+)?\s*(?:kWh|Ah|V)\b"),
        rule(r"tire chain|snow chain", "What speed or fitment limits apply to tire chains on the {vehicle}?", r"\b\d+\s*(?:km/h|mph)\b|\b\d{3}/\d{2}R\d{2}\b"),
    ],
    "infotainment_connectivity": [
        rule(r"bluetooth", "What Bluetooth functions are described for the {vehicle}?", r"phone|pair|connect|audio"),
        rule(r"apple carplay", "How do you connect Apple CarPlay in the {vehicle}?", r"plug|connect|USB|phone"),
        rule(r"android auto", "What connection steps are given for Android Auto in the {vehicle}?", r"plug|connect|USB|phone"),
        rule(r"voice command|voice recognition", "How do you start voice control in the {vehicle}?", r"press|button|speak"),
        rule(r"USB", "What can the USB connection be used for in the {vehicle}?", r"connect|charge|play|power"),
        rule(r"radio preset|preset station", "How are radio presets saved or selected in the {vehicle}?", r"save|store|press|select"),
        rule(r"navigation", "How do you enter a destination in the {vehicle} navigation system?", r"destination|address|route"),
        rule(r"wi.fi.*hotspot|hotspot", "How is the Wi-Fi hotspot configured in the {vehicle}?", r"connect|password|settings|network"),
        rule(r"phone call|hands.free phone|hands.free call", "How do you place a hands-free call in the {vehicle}?", r"call|contact|dial|phone"),
    ],
    "comfort_access": [
        rule(r"heated seat", "How do you use the heated seats in the {vehicle}?", r"heat|seat|press|switch"),
        rule(r"climate control", "How is automatic climate control operated in the {vehicle}?", r"temperature|auto|press|climate"),
        rule(r"seat adjustment|adjusting.*seat", "How is the driver's seat adjusted in the {vehicle}?", r"seat|adjust|move|switch"),
        rule(r"heated steering wheel", "How do you switch on the heated steering wheel in the {vehicle}?", r"steering|heat|press|switch"),
        rule(r"mirror defog|heated mirror", "How do you activate the heated mirrors in the {vehicle}?", r"mirror|defog|heat|switch"),
        rule(r"rear window defogg|rear defrost", "How do you use the rear-window defogger in the {vehicle}?", r"defog|defrost|window|press"),
        rule(r"power window", "How are the power windows operated in the {vehicle}?", r"window|switch|press|open"),
        rule(r"sunroof|moonroof", "How is the sunroof or moonroof operated in the {vehicle}?", r"roof|switch|open|close"),
        rule(r"interior light|ambient light", "How are interior lights controlled in the {vehicle}?", r"light|switch|press|interior"),
    ],
}


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def candidate_score(row, match):
    text = row["text"]
    first = text[:350]
    if not match.search(first) or re.search(r"(?:\.\s*){5,}", first):
        return None
    words = len(text.split())
    if words < 75 or words > 300 or not 30 <= int(row["page"]) <= 650:
        return None
    return 100 - min(first.casefold().find(match.search(first).group().casefold()), 100) / 5 - text.count("�") * 2 + min(words, 180) / 20


def select_candidates(section_rows, existing_pages, needed):
    pools = {category: [[] for _ in rules] for category, rules in RULES.items()}
    for row in section_rows:
        if row["page_id"] in existing_pages or not row["section"]:
            continue
        for category, rules in RULES.items():
            for index, (pattern, _, signal) in enumerate(rules):
                if not pattern.search(row["section"]):
                    continue
                score = candidate_score(row, pattern)
                match = pattern.search(row["text"][:350])
                evidence_window = row["text"][match.end():match.end() + 700] if match else ""
                if score is not None and signal.search(evidence_window):
                    pools[category][index].append((score, row))
    selected = []
    used_pages = set(existing_pages)
    for category, target in needed.items():
        used_sources = set()
        chosen = []
        rules = RULES[category]
        for pool in pools[category]:
            pool.sort(key=lambda item: (-item[0], int(item[1]["source_id"]), int(item[1]["page"])))
        # Round-robin topics keeps the category from collapsing to one template.
        while len(chosen) < target:
            progressed = False
            for index, pool in enumerate(pools[category]):
                if len(chosen) >= target:
                    break
                for _, row in pool:
                    if row["page_id"] in used_pages or row["source_id"] in used_sources:
                        continue
                    chosen.append((category, index, row))
                    used_pages.add(row["page_id"])
                    used_sources.add(row["source_id"])
                    progressed = True
                    break
            if not progressed:
                raise ValueError(f"Only {len(chosen)} distinct-manual candidates for {category}; need {target}")
        selected.extend(chosen)
    return selected


def find_fixed_gold(section_row, fixed_by_page, pattern):
    choices = fixed_by_page[section_row["page_id"]]
    if not choices:
        raise ValueError(f"No fixed passage for {section_row['page_id']}")
    focus = set(re.findall(r"[a-z0-9]+", section_row["text"][:500].casefold()))
    def score(row):
        text = row["text"].casefold()
        overlap = len(focus & set(re.findall(r"[a-z0-9]+", text)))
        return 100 * bool(pattern.search(row["text"])) + overlap
    return max(choices, key=score)["passage_id"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing populated questions.csv")
    args = parser.parse_args()
    with OUTPUT.open(encoding="utf-8-sig", newline="") as stream:
        if list(csv.DictReader(stream)) and not args.overwrite:
            parser.error("questions.csv already has rows; pass --overwrite only after reviewing edits")
    worksheet = read_csv(DATA / "retrieval_question_worksheet.csv")
    manuals = {row["id"]: row for row in read_csv(DATA / "manuals.csv")}
    existing_counts = Counter(row["target_intent"] for row in worksheet)
    targets = {
        "controls_driving": 36, "safety_driver_assistance": 36,
        "maintenance_service": 36, "warnings_troubleshooting": 36,
        "specifications_capacities": 36, "infotainment_connectivity": 35,
        "comfort_access": 35,
    }
    needed = {category: count - existing_counts[category] for category, count in targets.items()}
    existing_pages = {row["gold_page_id"] for row in worksheet if row["gold_page_id"]}
    section_rows = read_csv(DATA / "passages_section.csv")
    selected = select_candidates(section_rows, existing_pages, needed)
    section_by_id = {row["passage_id"]: row for row in section_rows}
    with (DATA / "question_revisions.tsv").open(encoding="utf-8", newline="") as stream:
        revised_questions = {row["question_id"]: row["question"] for row in csv.DictReader(stream, delimiter="\t")}
    expected_ids = {f"RQ{i:03d}" for i in range(61, 251)}
    if set(revised_questions) != expected_ids:
        raise ValueError(f"Question revisions must cover RQ061-RQ250: {len(revised_questions)} found")
    chosen_pages = {row["page_id"] for _, _, row in selected}
    chosen_pages.update(section_by_id[passage_id]["page_id"] for passage_id in PASSAGE_REVISIONS.values())
    fixed_by_page = defaultdict(list)
    with (DATA / "passages_fixed.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["page_id"] in chosen_pages:
                fixed_by_page[row["page_id"]].append(row)

    rows = []
    for row in worksheet:
        manual = manuals[row["source_id"]]
        url = manual["url"] + ("#page=" + row["gold_page_id"].split("-P")[-1].lstrip("0") if row["gold_page_id"] else "")
        rows.append({
            "question_id": row["question_id"], "question": row["question"],
            "intent": row["target_intent"], "source_id": row["source_id"],
            "gold_page_id": row["gold_page_id"],
            "gold_fixed_passage_id": row["gold_fixed_passage_id"],
            "gold_section_passage_id": row["gold_section_passage_id"],
            "answerable": row["target_answerable"], "paraphrase": row["target_paraphrase"],
            "paraphrase_of": row["paraphrase_of"], "split": row["split"],
            "source_url": url,
        })
    for category, index, passage in selected:
        question_id = f"RQ{len(rows)+1:03d}"
        if question_id in PASSAGE_REVISIONS:
            passage = section_by_id[PASSAGE_REVISIONS[question_id]]
        manual = manuals[passage["source_id"]]
        vehicle = f"{manual['year']} {manual['model']}"
        pattern, template, _ = RULES[category][index]
        question = revised_questions[question_id]
        page = int(passage["page"])
        rows.append({
            "question_id": question_id, "question": question,
            "intent": category, "source_id": passage["source_id"],
            "gold_page_id": passage["page_id"],
            "gold_fixed_passage_id": find_fixed_gold(passage, fixed_by_page, pattern),
            "gold_section_passage_id": passage["passage_id"],
            "answerable": "true", "paraphrase": "false", "paraphrase_of": "",
            "split": "intent_pool", "source_url": f"{manual['url']}#page={page}",
        })
    counts = Counter(row["intent"] for row in rows)
    if len(rows) != 250 or counts != Counter(targets):
        raise ValueError(f"Unexpected output counts: {len(rows)}, {counts}")
    temporary = OUTPUT.with_suffix(".csv.part")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(OUTPUT)
    print(f"Wrote {len(rows)} draft questions to {OUTPUT}")
    for category, count in counts.items():
        print(f"  {category}: {count}")


if __name__ == "__main__":
    main()
