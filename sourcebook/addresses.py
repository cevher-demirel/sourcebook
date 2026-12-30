"""The web address of every page in data/docs, for apps that can't see my files.

uv run python -m sourcebook.addresses
"""
import json
from pathlib import Path

from sourcebook.chunk import DOCS, doc_id_of

OUT = Path("data/addresses.json")
SITE = "https://kubernetes.io/docs/"


def web_address(doc_id: str) -> str:
    path = f"/{doc_id}".removesuffix("/_index").strip("/")
    return f"{SITE}{path}/" if path else SITE


def main() -> None:
    pages = sorted(doc_id_of(file) for file in DOCS.rglob("*.md"))
    addresses = {page: web_address(page) for page in pages}
    OUT.write_text(json.dumps(addresses, indent=1) + "\n", encoding="utf-8")
    print(f"{len(addresses)} addresses -> {OUT}")


if __name__ == "__main__":
    main()
