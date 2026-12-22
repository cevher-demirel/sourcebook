"""Embed chunks and questions with one local model, so both land in the same space."""
import json
import sys
from functools import cache
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUESTION_PREFIX = "Represent this sentence for searching relevant passages: "
CHUNKS = Path("data/index/chunks.jsonl")
VECTORS = Path("data/index/vectors.npy")


@cache
def model() -> SentenceTransformer:
    return SentenceTransformer(MODEL_NAME)


def embed_chunks(texts: list[str]) -> np.ndarray:
    return model().encode(texts, normalize_embeddings=True, convert_to_numpy=True)


def embed_question(question: str) -> np.ndarray:
    return model().encode(
        [QUESTION_PREFIX + question], normalize_embeddings=True, convert_to_numpy=True
    )[0]


def too_long(texts: list[str]) -> list[tuple[int, int]]:
    limit = model().max_seq_length
    lengths = [len(model().tokenizer(text)["input_ids"]) for text in texts]
    return [(i, n) for i, n in enumerate(lengths) if n > limit]


def main() -> None:
    rows = [json.loads(line) for line in CHUNKS.read_text(encoding="utf-8").splitlines()]
    texts = [row["text"] for row in rows]
    vectors = embed_chunks(texts)
    np.save(VECTORS, vectors)
    print(f"{vectors.shape[0]} chunks x {vectors.shape[1]} numbers -> {VECTORS}")
    for i, n in too_long(texts):
        print(f"over {model().max_seq_length} tokens: {rows[i]['id']} ({n} tokens)", file=sys.stderr)


if __name__ == "__main__":
    main()
