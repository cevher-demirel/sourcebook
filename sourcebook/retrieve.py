"""Two retrievers over the store's chunk IDs, dense and keyword, fused by reciprocal rank."""
import re
from functools import cache

from rank_bm25 import BM25Okapi

from sourcebook.embed import embed_question
from sourcebook.ingest import TEAM_ACL, collection

TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DEPTH = 50
K = 60


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


@cache
def keyword_index() -> tuple[list[str], list[str], BM25Okapi]:
    records = collection().get(include=["documents", "metadatas"])
    acls = [facts["acl"] for facts in records["metadatas"]]
    return records["ids"], acls, BM25Okapi([tokenize(text) for text in records["documents"]])


def dense(question: str, n: int = DEPTH, team: bool = False) -> list[str]:
    allowed = None if team else {"acl": {"$ne": TEAM_ACL}}
    hits = collection().query(
        query_embeddings=[embed_question(question)], n_results=n, where=allowed, include=[]
    )
    return hits["ids"][0]


def keyword(question: str, n: int = DEPTH, team: bool = False) -> list[str]:
    ids, acls, index = keyword_index()
    scores = index.get_scores(tokenize(question))
    rows = zip(ids, acls, scores, strict=True)
    seen = [(chunk_id, score) for chunk_id, acl, score in rows if team or acl != TEAM_ACL]
    ranked = sorted(seen, key=lambda pair: pair[1], reverse=True)
    return [chunk_id for chunk_id, score in ranked[:n] if score > 0]


def rrf(rankings: list[list[str]], k: int = K) -> list[tuple[str, float]]:
    totals: dict[str, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            totals[chunk_id] = totals.get(chunk_id, 0.0) + 1 / (k + rank)
    return sorted(totals.items(), key=lambda pair: pair[1], reverse=True)


def hybrid(question: str, n: int = 5, depth: int = DEPTH, team: bool = False) -> list[tuple[str, float]]:
    return rrf([dense(question, depth, team), keyword(question, depth, team)])[:n]
