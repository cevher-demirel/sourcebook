"""Count the corpus's documents by acl, to check the rule against data/README.md."""
from collections import Counter

from sourcebook.chunk import DOCS
from sourcebook.ingest import acl_for

counts = Counter(acl_for(path.relative_to(DOCS).with_suffix("").as_posix()) for path in DOCS.rglob("*.md"))
print(dict(counts))
