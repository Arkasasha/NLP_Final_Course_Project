"""Persist and validate the section-aware BM25 index used by the API."""

import hashlib
import json
import os
import sqlite3
import uuid
from pathlib import Path

from scripts.evaluate_bm25 import WEIGHTS, build_index

ROOT = Path(__file__).resolve().parents[1]
PASSAGES = ROOT / "data" / "passages_section.csv"
ASSETS = ROOT / "results" / "retrieval_assets"
INDEX = ASSETS / "bm25_section.db"
MANIFEST = ASSETS / "bm25_section.json"
TOKENIZER = "porter unicode61"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def ensure_index():
    """Return (index path, passage count), rebuilding only when inputs change."""
    fingerprint = sha256(PASSAGES)
    expected = {"source_sha256": fingerprint, "tokenizer": TOKENIZER,
                "column_weights": list(WEIGHTS), "source": "data/passages_section.csv"}
    if INDEX.exists() and MANIFEST.exists():
        try:
            current = json.loads(MANIFEST.read_text(encoding="utf-8"))
            if all(current.get(key) == value for key, value in expected.items()):
                db = sqlite3.connect(f"file:{INDEX.as_posix()}?mode=ro", uri=True)
                try:
                    count = db.execute("SELECT count(*) FROM passages").fetchone()[0]
                finally:
                    db.close()
                if count == current.get("passage_count"):
                    return INDEX, count
        except (OSError, sqlite3.DatabaseError, ValueError, KeyError):
            pass
    ASSETS.mkdir(parents=True, exist_ok=True)
    temporary = ASSETS / f"bm25_section.{uuid.uuid4().hex}.tmp"
    try:
        connection = sqlite3.connect(temporary)
        try:
            connection.execute("PRAGMA journal_mode=OFF")
            count, _ = build_index(connection, PASSAGES)
        finally:
            connection.close()
        os.replace(temporary, INDEX)
        record = dict(expected, passage_count=count)
        manifest_tmp = MANIFEST.with_suffix(".json.tmp")
        manifest_tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        os.replace(manifest_tmp, MANIFEST)
        return INDEX, count
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    path, count = ensure_index()
    print(f"Ready: {count} passages in {path}")
