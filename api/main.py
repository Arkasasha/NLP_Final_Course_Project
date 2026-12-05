"""Baseline FastAPI service: BM25 retrieval and TF-IDF intent classification."""

import csv
import json
import re
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

import joblib
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from scripts.evaluate_bm25 import WEIGHTS, query_terms
from scripts.build_retrieval_index import ensure_index

ROOT = Path(__file__).resolve().parents[1]
PASSAGES = ROOT / "data" / "passages_section.csv"
MODEL = ROOT / "models" / "intent_tfidf_seed_87.joblib"
CALIBRATION = ROOT / "results" / "refusal_tuning_run.json"
REFUSAL_MESSAGE = "I couldn't find enough evidence in the manuals to answer this question."
STATIC = Path(__file__).resolve().parent / "static"


def register_frontend(service: FastAPI) -> None:
    service.mount("/static", StaticFiles(directory=STATIC), name="static")

    @service.get("/", include_in_schema=False)
    def home():
        return FileResponse(STATIC / "index.html")


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=10)

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question must contain text")
        return value


class Passage(BaseModel):
    rank: int
    passage_id: str
    page_id: str
    source_id: str
    model: str
    year: str
    section: str
    page: int
    text: str
    score: float
    source_url: str


class AskResponse(BaseModel):
    question: str
    intent: str
    intent_confidence: float
    refused: bool
    refusal_message: str | None
    evidence_score: float
    refusal_threshold: float
    passages: list[Passage]
    best_passage: Passage | None
    key_sentence: str | None
    highlighted_text: str | None


def highlight_key_sentence(question: str, passage_text: str) -> tuple[str | None, str | None]:
    """Select a sentence copied from the passage, using query-term overlap."""
    normalized = re.sub(r"\s+", " ", passage_text).strip()
    blocks = [re.sub(r"\s+", " ", block).strip()
              for block in re.split(r"\n\s*\n", passage_text) if block.strip()]
    sentences = [s.strip() for block in blocks
                 for s in re.split(r"(?<=[.!?])\s+", block) if s.strip()]
    candidates = [s for s in sentences if len(s) >= 25] or sentences
    if not candidates:
        return None, None
    terms = set(re.findall(r"[a-z0-9]+", query_terms(question).lower()))
    def score(sentence: str) -> tuple[int, float]:
        words = re.findall(r"[a-z0-9]+", sentence.lower())
        overlap = len(terms.intersection(words))
        return overlap, overlap / max(len(words), 1)
    sentence = max(candidates, key=score)
    return sentence, normalized.replace(sentence, f"**{sentence}**", 1)


@asynccontextmanager
async def retrieval_lifespan(app: FastAPI):
    calibration = json.loads(CALIBRATION.read_text(encoding="utf-8"))
    if calibration["chunk_strategy"] != "section_aware":
        raise ValueError("Refusal threshold was calibrated for a different chunk strategy")
    app.state.threshold = float(calibration["threshold"])

    # Keep metadata beside the index because the existing FTS baseline indexes only searchable fields.
    metadata = {}
    with PASSAGES.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            metadata[row["passage_id"]] = (row["source_id"], int(row["page"]), row["source_url"])
    app.state.metadata = metadata
    db_path, count = ensure_index()
    app.state.db_path = db_path
    app.state.passage_count = count
    yield


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not MODEL.exists():
        raise FileNotFoundError(f"Missing intent model: {MODEL}; run scripts/train_intent_classifiers.py")
    bundle = joblib.load(MODEL)
    app.state.vectorizer = bundle["vectorizer"]
    app.state.classifier = bundle["classifier"]
    async with retrieval_lifespan(app):
        yield


app = FastAPI(title="Automotive Manual Assistant", lifespan=lifespan)
register_frontend(app)


@app.get("/health")
def health():
    return {"status": "ready", "passages": app.state.passage_count,
            "retriever": "bm25_section_aware", "intent_model": MODEL.name}


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    features = app.state.vectorizer.transform([request.question])
    classifier = app.state.classifier
    probabilities = classifier.predict_proba(features)[0]
    best = int(probabilities.argmax())
    intent = str(classifier.classes_[best])

    return make_response(app, request, intent, float(probabilities[best]))


def make_response(service: FastAPI, request: AskRequest, intent: str,
                  intent_confidence: float) -> AskResponse:
    expression = query_terms(request.question)
    passages = []
    if expression:
        weights = ",".join(str(weight) for weight in WEIGHTS)
        sql = (
            "SELECT passage_id, page_id, model, year, section, text, "
            f"bm25(passages,{weights}) AS bm25_score "
            "FROM passages WHERE passages MATCH ? ORDER BY bm25_score LIMIT ?"
        )
        connection = sqlite3.connect(service.state.db_path)
        try:
            for rank, (passage_id, page_id, model, year, section, passage_text, raw_score) in enumerate(
                connection.execute(sql, (expression, request.top_k)), 1
            ):
                source_id, page, source_url = service.state.metadata[passage_id]
                passages.append(Passage(
                    rank=rank, passage_id=passage_id, page_id=page_id,
                    source_id=source_id, model=model, year=year, section=section,
                    page=page, text=passage_text, score=-raw_score, source_url=source_url,
                ))
        finally:
            connection.close()

    evidence_score = passages[0].score if passages else 0.0
    refused = evidence_score < service.state.threshold
    best_passage = None
    key_sentence = highlighted_text = None
    if passages and not refused:
        terms = set(re.findall(r"[a-z0-9]+", query_terms(request.question).lower()))
        candidates = [(passage, *highlight_key_sentence(request.question, passage.text))
                      for passage in passages]
        best_passage, key_sentence, highlighted_text = max(
            candidates,
            key=lambda item: (len(terms & set(re.findall(r"[a-z0-9]+", (item[1] or "").lower()))),
                              item[0].score),
        )
    return AskResponse(
        question=request.question, intent=intent, intent_confidence=intent_confidence,
        refused=refused, refusal_message=REFUSAL_MESSAGE if refused else None,
        evidence_score=evidence_score, refusal_threshold=service.state.threshold,
        passages=passages,
        best_passage=best_passage, key_sentence=key_sentence,
        highlighted_text=highlighted_text,
    )
