"""Print the dense, keyword and fused top five side by side, each ID shortened to page#chunk."""
import sys

from sourcebook.retrieve import dense, hybrid, keyword, tokenize


def short(chunk_id: str) -> str:
    return chunk_id.rsplit("/", 1)[-1]


question = sys.argv[1]
fused = [chunk_id for chunk_id, _ in hybrid(question)]
print(tokenize(question))
print(f"{'dense':<32}{'keyword':<32}{'fused':<32}")
for row in zip(dense(question, 5), keyword(question, 5) + [""] * 5, fused, strict=False):
    print("".join(f"{short(chunk_id):<32}" for chunk_id in row))
