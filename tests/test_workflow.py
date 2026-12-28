import json
from decimal import Decimal

import pytest

from groundtruth import ways
from sourcebook import workflow


@pytest.fixture
def written(monkeypatch):
    def write(searches):
        monkeypatch.setattr(workflow, "write_searches", lambda question: searches)

    return write


def test_one_search_for_each_part(written):
    written(["pod grace period seconds", "init container purpose"])
    assert workflow.searches_for("Grace period and init containers?") == [
        "pod grace period seconds",
        "init container purpose",
    ]


def test_never_more_than_three_searches(written):
    written(["a", "b", "c", "d", "e"])
    assert workflow.searches_for("five things") == ["a", "b", "c"]


def test_empty_searches_are_left_out(written):
    written(["", "   ", "startup probe"])
    assert workflow.searches_for("slow start?") == ["startup probe"]


def test_no_searches_means_the_question_itself(written):
    written([])
    assert workflow.searches_for("What is a pod?") == ["What is a pod?"]


@pytest.mark.parametrize("problem", ["no text", "not json"])
def test_an_unreadable_reply_means_the_question_itself(monkeypatch, problem):
    def broken(question):
        if problem == "no text":
            raise workflow.NoText("stop reason: max_tokens")
        return workflow.Searches.model_validate_json("this is not json")

    monkeypatch.setattr(workflow, "write_searches", broken)
    assert workflow.searches_for("What is a pod?") == ["What is a pod?"]


def test_each_part_gets_its_chunks(monkeypatch):
    found = {
        "secrets": [(f"secret#{n}", 0.0) for n in range(10)],
        "labels": [(f"labels#{n}", 0.0) for n in range(10)],
    }
    asked = []

    def fake_hybrid(question, n, depth, team=False):
        asked.append((question, n, depth))
        return found[question][:n]

    monkeypatch.setattr(workflow, "hybrid", fake_hybrid)
    top = workflow.run(["secrets", "labels"])
    assert len(top) == workflow.ENOUGH
    assert top[:2] in (["secret#0", "labels#0"], ["labels#0", "secret#0"])
    assert asked == [("secrets", 10, 10), ("labels", 10, 10)]


def test_pairs_make_one_question_of_two():
    questions = [({"a"}, "One?"), ({"b"}, "Two?"), ({"c"}, "Three?"), ({"d"}, "Four?"), ({"e"}, "Five?")]
    assert ways.pairs(questions) == [([{"a"}, {"b"}], "One? Two?"), ([{"c"}, {"d"}], "Three? Four?")]


def test_right_needs_a_page_for_each_part():
    needs = [{"pods/pod-lifecycle", "pods/pod-termination"}, {"pods/init-containers"}]
    both = [{"page": "pods/pod-termination"}, {"page": "pods/init-containers"}]
    half = [{"page": "pods/pod-lifecycle"}]
    assert ways.right(needs, both)
    assert not ways.right(needs, half)
    assert not ways.right(needs, [])


def test_cents_and_calls_come_from_the_log_rows():
    new = [
        {"ok": True, "model": "m", "cost_usd": "0.00012", "latency_s": 1.0},
        {"ok": False, "model": "m", "latency_s": 0.5},
        {"ok": True, "model": "m", "cost_usd": "0.00030", "latency_s": 2.5},
    ]
    assert ways.calls_made(new) == 2
    assert ways.cents(new) == Decimal("0.042")
    assert ways.seconds(new, of=2) == 2.0


def test_an_unknown_price_stops_the_count():
    with pytest.raises(SystemExit):
        ways.cents([{"ok": True, "model": "claude-new", "cost_usd": None, "latency_s": 1.0}])


def test_ways_counts_and_saves_without_claude(tmp_path, monkeypatch):
    questions = tmp_path / "questions.txt"
    questions.write_text("p/a | A?\np/b | B?\n", encoding="utf-8")
    log = tmp_path / "calls.jsonl"
    monkeypatch.setattr(ways, "QUESTIONS", questions)
    monkeypatch.setattr(ways, "RESULTS", tmp_path / "ways.json")
    monkeypatch.setattr(ways, "LOG", log)

    def logged(pages, calls):
        with log.open("a", encoding="utf-8") as f:
            for _ in range(calls):
                f.write(json.dumps({"ok": True, "model": "m", "cost_usd": "0.0001", "latency_s": 1.0}) + "\n")
        return "an answer", [{"page": page} for page in pages]

    fake_ways = {
        "one search": lambda question: logged(["p/a"], 1),
        "workflow": lambda question: logged(["p/a", "p/b"], 2),
    }
    monkeypatch.setattr(ways, "WAYS", fake_ways)
    monkeypatch.setattr("sys.argv", ["ways"])
    ways.main()
    saved = json.loads((tmp_path / "ways.json").read_text(encoding="utf-8"))
    assert saved["of"] == 1
    assert saved["found"] == {"one search": 0, "workflow": 1}
    assert saved["calls"] == {"one search": 1, "workflow": 2}
    assert saved["questions"] == {"A? B?": {"one search": False, "workflow": True}}
