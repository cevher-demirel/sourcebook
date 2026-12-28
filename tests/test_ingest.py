from pathlib import Path

from sourcebook.chunk import doc_id_of
from sourcebook.ingest import BATCH, TEAM_ACL, acl_for, batches, stale


def test_batches_cover_every_item_once():
    items = list(range(2 * BATCH + 1))
    parts = batches(items)
    assert [len(items[part]) for part in parts] == [BATCH, BATCH, 1]
    assert [item for part in parts for item in items[part]] == items


def test_no_items_no_batches():
    assert batches([]) == []


def test_a_team_page_gets_team_in_front_and_a_kubernetes_page_keeps_its_id():
    assert doc_id_of(Path("data/team/on-call/falcon.md")) == "team/on-call/falcon"
    assert doc_id_of(Path("data/docs/concepts/workloads/pods/_index.md")) == "concepts/workloads/pods/_index"


def test_team_pages_are_for_the_team_only():
    assert acl_for("team/on-call/falcon") == TEAM_ACL
    assert acl_for("concepts/workloads/pods/_index") == "public"


def test_ingesting_one_folder_never_deletes_another():
    stored = {
        "concepts/workloads/pods/_index#0": "data/docs/concepts/workloads/pods/_index.md",
        "team/on-call/falcon#0": "data/team/on-call/falcon.md",
        "team/on-call/gone#0": "data/team/on-call/gone.md",
    }
    assert stale(stored, {"team/on-call/falcon#0"}, ["data/team"]) == ["team/on-call/gone#0"]
