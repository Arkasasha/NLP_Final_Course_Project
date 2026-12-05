"""Persist E5 passage embeddings without reading evaluation questions.

Run from the repository root: python -m scripts.build_dense_embeddings
Requires sentence-transformers, torch, and numpy. The cache is resumable and
validated against the exact passage CSV and pinned model revision.
"""

import argparse

from scripts.evaluate_dense import DATA, encode_corpus, load_model, read_csv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strategy", choices=("section", "fixed", "both"), default="both")
    args = parser.parse_args()
    model, device = load_model()
    batch_size = 64 if device == "cuda" else 16
    strategies = ("section", "fixed") if args.strategy == "both" else (args.strategy,)
    for strategy in strategies:
        path = DATA / f"passages_{strategy}.csv"
        rows = read_csv(path)
        vectors, seconds, fingerprint, _ = encode_corpus(model, rows, path, batch_size, strategy)
        print(f"Saved {strategy}: {vectors.shape}, source SHA-256 {fingerprint}, {seconds:.1f}s")


if __name__ == "__main__":
    main()
