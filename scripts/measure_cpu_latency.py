"""Measure localhost HTTP latency of the CPU baseline on distinct questions.

Start api.main with Uvicorn first, then run this script. It does not use either
held-out evaluation split and does not change model or retrieval settings.
"""

import argparse
import csv
import json
import os
import platform
import random
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import psutil

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "data" / "classifier_questions.csv"
RESULTS = ROOT / "results"


def cpu_name():
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    return platform.processor() or "unknown"


def select_questions(count):
    with QUESTIONS.open(encoding="utf-8-sig", newline="") as stream:
        rows = [row for row in csv.DictReader(stream)
                if row["split"] != "retrieval_final" and row["classifier_split"] != "test"]
    groups = defaultdict(list)
    for row in rows:
        groups[row["intent"]].append(row)
    for group in groups.values():
        group.sort(key=lambda row: row["question_id"])
    chosen = []
    while len(chosen) < count:
        progressed = False
        for intent in sorted(groups):
            if groups[intent] and len(chosen) < count:
                chosen.append(groups[intent].pop(0))
                progressed = True
        if not progressed:
            raise ValueError(f"Only {len(chosen)} eligible distinct questions, need {count}")
    random.Random(42).shuffle(chosen)
    return chosen


def send(url, question):
    payload = json.dumps({"question": question, "top_k": 5}).encode("utf-8")
    request = Request(url, payload, {"Content-Type": "application/json"}, method="POST")
    started = time.perf_counter_ns()
    with urlopen(request, timeout=30) as response:
        body = response.read()
        status = response.status
    milliseconds = (time.perf_counter_ns() - started) / 1_000_000
    if status != 200:
        raise RuntimeError(f"API returned HTTP {status}")
    data = json.loads(body)
    return milliseconds, data


def percentile(values, proportion):
    ordered = sorted(values)
    position = (len(ordered) - 1) * proportion
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8765/ask")
    parser.add_argument("--count", type=int, default=60)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--machine-owner", default="not recorded")
    args = parser.parse_args()
    if args.count < 50 or args.warmup < 0:
        parser.error("count must be at least 50 and warmup nonnegative")
    if not args.url.startswith("http://127.0.0.1:"):
        parser.error("use a local 127.0.0.1 API URL for this CPU measurement")
    rows = select_questions(args.count)
    for row in rows[:args.warmup]:
        send(args.url, row["question"])
    observations = []
    for row in rows:
        milliseconds, response = send(args.url, row["question"])
        observations.append({"question_id": row["question_id"], "intent": row["intent"],
                             "latency_ms": round(milliseconds, 3), "refused": response["refused"],
                             "passages_returned": len(response["passages"])})
    values = [row["latency_ms"] for row in observations]
    import fastapi, sklearn, uvicorn
    report = {
        "measured_utc": datetime.now(timezone.utc).isoformat(),
        "endpoint": args.url, "method": "POST", "client": "urllib over localhost",
        "request_order_seed": 42, "question_source": "data/classifier_questions.csv",
        "question_selection": "round-robin across intents; train/validation only; no retrieval_final or classifier test",
        "questions": len(observations), "warmup_requests_excluded": min(args.warmup, len(rows)),
        "top_k": 5, "server": "uvicorn api.main:app; BM25 plus TF-IDF; CPU only",
        "index_build_excluded": True, "model_load_excluded": True,
        "median_ms": round(statistics.median(values), 3),
        "p95_ms": round(percentile(values, 0.95), 3),
        "min_ms": round(min(values), 3), "max_ms": round(max(values), 3),
        "mean_ms": round(statistics.mean(values), 3),
        "refused": sum(row["refused"] for row in observations),
        "intent_counts": dict(sorted(Counter(row["intent"] for row in observations).items())),
        "machine": {"owner": args.machine_owner,
                    "cpu": cpu_name(), "physical_cores": psutil.cpu_count(logical=False),
                    "logical_processors": os.cpu_count(),
                    "ram_gib": round(psutil.virtual_memory().total / 1024**3, 2),
                    "os": platform.platform(), "python": platform.python_version(),
                    "fastapi": fastapi.__version__, "uvicorn": uvicorn.__version__,
                    "scikit_learn": sklearn.__version__},
    }
    RESULTS.mkdir(exist_ok=True)
    with (RESULTS / "cpu_latency_requests.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=observations[0])
        writer.writeheader()
        writer.writerows(observations)
    (RESULTS / "cpu_latency_run.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
