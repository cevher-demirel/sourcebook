from sourcebook.ingest import BATCH, batches


def test_batches_cover_every_item_once():
    items = list(range(2 * BATCH + 1))
    parts = batches(items)
    assert [len(items[part]) for part in parts] == [BATCH, BATCH, 1]
    assert [item for part in parts for item in items[part]] == items


def test_no_items_no_batches():
    assert batches([]) == []
