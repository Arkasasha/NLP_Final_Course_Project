# Multilingual dense retrieval versus BM25

## Setup

The dense retriever is [`intfloat/multilingual-e5-small`](https://huggingface.co/intfloat/multilingual-e5-small), pinned to revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. Following the model card, questions are encoded as `query: {question}` and corpus passages as `passage: {year} {model} {section} {text}`. The model uses 512-token truncation; embeddings are normalized and ranked by cosine similarity. The passage text and metadata correspond to the fields searched by the BM25 baseline. The model supports multiple languages, but this experiment contains English questions and English manuals, so it does not measure cross-language retrieval.

Both retrievers search the full fixed-overlap corpus (55,144 passages) or the full section-aware corpus (51,542 passages), respectively. They are evaluated on the same 30 frozen `retrieval_tune` questions. Exact gold passage IDs determine ranks. Recall@k and MRR are calculated over the 25 answerable questions; the five unanswerable questions are searched but excluded from these metrics. The 30 `retrieval_final` questions were not used.

| Retriever | Chunks | Recall@1 | Recall@3 | Recall@5 | MRR |
|---|---|---:|---:|---:|---:|
| BM25 | Fixed overlap | 0.24 | 0.64 | 0.72 | 0.453 |
| Multilingual E5 small | Fixed overlap | 0.12 | 0.28 | 0.36 | 0.249 |
| BM25 | Section-aware | 0.24 | 0.72 | 0.76 | 0.482 |
| Multilingual E5 small | Section-aware | 0.24 | 0.48 | 0.48 | 0.383 |

BM25 performs better on this tuning set for both chunking strategies. The largest gap is Recall@5 on fixed-overlap chunks (0.72 versus 0.36). Section-aware chunks improve the dense retriever's Recall@5 to 0.48. The result is specific to these English questions, manual corpus, model, input format, and exact-passage gold labels. It does not show that BM25 is generally superior to multilingual dense retrieval. A likely explanation to investigate is that many questions reuse exact vehicle names and manual terms, which BM25 can match directly; this is an inference rather than a measured cause.

Reproduce with `.venv\Scripts\python.exe scripts\evaluate_dense.py` after installing `sentence-transformers`, `torch`, and `numpy`. Embeddings are cached under the ignored `results/dense_cache/` directory. Detailed outputs: `retrieval_tuning_comparison.csv`, `dense_tuning_predictions.csv`, `dense_tuning_metrics.csv`, and `dense_tuning_run.json`.
