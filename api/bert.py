"""Second API: fine-tuned BERT intent classifier with the shared BM25 retriever."""

from contextlib import asynccontextmanager

import torch
from fastapi import FastAPI
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from api.main import AskRequest, AskResponse, ROOT, make_response, register_frontend, retrieval_lifespan

MODEL = ROOT / "models" / "intent_bert_seed_42"
MAX_LENGTH = 96  # Same length used for training and held-out evaluation.


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not MODEL.exists():
        raise FileNotFoundError(f"Missing BERT checkpoint: {MODEL}; run scripts/train_intent_classifiers.py")
    app.state.tokenizer = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
    app.state.classifier = AutoModelForSequenceClassification.from_pretrained(
        MODEL, local_files_only=True, use_kernels=False
    ).to("cpu")
    app.state.classifier.eval()
    async with retrieval_lifespan(app):
        yield


app = FastAPI(title="Automotive Manual Assistant — BERT", lifespan=lifespan)


register_frontend(app)


@app.get("/health")
def health():
    return {"status": "ready", "passages": app.state.passage_count,
            "retriever": "bm25_section_aware", "intent_model": MODEL.name}


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    tokens = app.state.tokenizer(
        request.question, padding="max_length", truncation=True,
        max_length=MAX_LENGTH, return_tensors="pt",
    )
    with torch.inference_mode():
        logits = app.state.classifier(
            input_ids=tokens["input_ids"],
            attention_mask=tokens["attention_mask"],
        ).logits[0]
        probabilities = torch.softmax(logits, dim=-1)
    best = int(probabilities.argmax())
    intent = app.state.classifier.config.id2label[best]
    return make_response(app, request, intent, float(probabilities[best]))
