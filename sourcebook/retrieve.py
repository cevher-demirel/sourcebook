"""Two retrievers over the store's chunk IDs, dense and keyword, fused by reciprocal rank."""
import re
from functools import cache

from rank_bm25 import BM25Okapi

from sourcebook.embed import embed_question
from sourcebook.ingest import collection

TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DEPTH = 50
K = 60


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


@cache
def keyword_index() -> tuple[list[str], BM25Okapi]:
    records = collection().get(include=["documents"])
    return records["ids"], BM25Okapi([tokenize(text) for text in records["documents"]])


def dense(question: str, n: int = DEPTH) -> list[str]:
    hits = collection().query(query_embeddings=[embed_question(question)], n_results=n, include=[])
    return hits["ids"][0]


def keyword(question: str, n: int = DEPTH) -> list[str]:
    ids, index = keyword_index()
    scores = index.get_scores(tokenize(question))
    ranked = sorted(zip(ids, scores, strict=True), key=lambda pair: pair[1], reverse=True)
    return [chunk_id for chunk_id, score in ranked[:n] if score > 0]


def rrf(rankings: list[list[str]], k: int = K) -> list[tuple[str, float]]:
    totals: dict[str, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            totals[chunk_id] = totals.get(chunk_id, 0.0) + 1 / (k + rank)
    return sorted(totals.items(), key=lambda pair: pair[1], reverse=True)


def hybrid(question: str, n: int = 5, depth: int = DEPTH) -> list[tuple[str, float]]:
    return rrf([dense(question, depth), keyword(question, depth)])[:n]
