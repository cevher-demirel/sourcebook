"""The chunks the answer program gives the model: words and meaning fused by rank, best first.

uv run python -m sourcebook.search "How long does Kubernetes wait before it force-kills a pod?"
uv run python -m sourcebook.search --text "How long does Kubernetes wait before it force-kills a pod?"
"""
import sys
from collections.abc import Callable

from sourcebook.ingest import collection
from sourcebook.retrieve import hybrid

DEPTH = 10
SHOWN = 5


def one_search(question: str, team: bool = False) -> list[str]:
    """The IDs of the top chunks for the question as it is, best first."""
    return [chunk_id for chunk_id, _ in hybrid(question, n=SHOWN, depth=DEPTH, team=team)]


def search(question: str, ranked: Callable[..., list[str]] = one_search, team: bool = False) -> list[dict]:
    """The chunks that ranked gives for the question, best first, each with its page, text and facts.

    The team's pages are only searched with team=True, which comes from the command line.
    """
    ids = ranked(question, team=team)
    records = collection().get(ids=ids, include=["documents", "metadatas"])
    rows = zip(records["ids"], records["documents"], records["metadatas"], strict=True)
    found = {
        chunk_id: {"id": chunk_id, "page": facts["doc_id"], "text": text, **facts}
        for chunk_id, text, facts in rows
    }
    return [found[chunk_id] for chunk_id in ids]


def main() -> None:
    show_text = "--text" in sys.argv[1:]
    question = " ".join(word for word in sys.argv[1:] if word != "--text")
    if not question:
        sys.exit('Ask something: uv run python -m sourcebook.search [--text] "question"')
    for place, chunk in enumerate(search(question), start=1):
        print(f"{place}. {chunk['id']}  ({chunk['section']})")
        if show_text:
            print(f"{chunk['text']}\n")


if __name__ == "__main__":
    main()
