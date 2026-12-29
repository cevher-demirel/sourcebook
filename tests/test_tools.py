import json
from types import SimpleNamespace as Call

import pytest

from sourcebook.agent import tools


def in_stock(product_number: str) -> str:
    """Says how many of one product are in the warehouse right now.

    The documents describe the products, but they don't know how many are left.
    The number is a letter and four digits, like D-4410. The page of the product has it.
    """
    return f"In the warehouse right now: 12 of {product_number}"


def two_texts(team: str, day: str) -> str:
    """Two arguments."""
    return f"{team} on {day}"


@pytest.fixture
def log(tmp_path, monkeypatch):
    file = tmp_path / "tools.jsonl"
    monkeypatch.setattr(tools, "LOG", file)
    return file


def lines(file):
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def test_a_card_is_made_of_the_function_itself():
    card = tools.card_of(in_stock)
    assert card["name"] == "in_stock"
    assert card["description"].startswith("Says how many of one product")
    assert card["description"].endswith("The page of the product has it.")
    assert card["input_schema"] == {
        "type": "object",
        "properties": {"product_number": {"type": "string"}},
        "required": ["product_number"],
    }


def test_every_argument_is_a_required_text():
    schema = tools.card_of(two_texts)["input_schema"]
    assert schema["properties"] == {"team": {"type": "string"}, "day": {"type": "string"}}
    assert schema["required"] == ["team", "day"]


def test_the_search_card_keeps_its_three_sentences():
    card = tools.card_of(tools.tools_for(False)[0])
    assert card["name"] == "search_docs"
    assert card["input_schema"]["required"] == ["query"]
    assert "also for a name that you've just read" in " ".join(card["description"].split())


def test_the_other_tools_come_only_with_team():
    assert [tool.__name__ for tool in tools.tools_for(False)] == ["search_docs"]
    with_team = tools.tools_for(True)
    assert len(with_team) == 3
    assert with_team[1].__module__ == "sourcebook.agent.schedule"
    assert with_team[2].__name__ == "send_message"


def test_whose_pages_the_search_sees_is_my_code(monkeypatch):
    seen = []
    monkeypatch.setattr(tools, "search", lambda query, team=False: seen.append(team) or [])
    tools.tools_for(False)[0]("Falcon")
    tools.tools_for(True)[0]("Falcon")
    assert seen == [False, True]


def test_a_list_of_blocks_goes_back_as_it_is(log):
    block = tools.as_source("team/services/payments", "The Falcon team")
    result = tools.run([lambda query: [block]], Call(id="c1", name="<lambda>", input={"query": "x"}))
    assert result == {"type": "tool_result", "tool_use_id": "c1", "content": [block]}


def test_a_text_becomes_one_quotable_block(log):
    result = tools.run([in_stock], Call(id="c1", name="in_stock", input={"product_number": "D-4410"}))
    assert result["content"] == [
        {
            "type": "search_result",
            "source": "in_stock",
            "title": "in_stock",
            "content": [{"type": "text", "text": "In the warehouse right now: 12 of D-4410"}],
            "citations": {"enabled": True},
        }
    ]


def test_an_error_goes_back_with_its_type_and_words(log):
    def lookup(name):
        raise KeyError(name)

    result = tools.run([lookup], Call(id="c1", name="lookup", input={"name": "payments"}))
    assert result == {
        "type": "tool_result",
        "tool_use_id": "c1",
        "content": "KeyError: 'payments'",
        "is_error": True,
    }


def test_every_call_leaves_a_line(log):
    def lookup(name):
        raise KeyError(name)

    tools.run([lookup], Call(id="c1", name="lookup", input={"name": "payments"}))
    tools.run([in_stock], Call(id="c2", name="in_stock", input={"product_number": "D-4410"}))
    assert lines(log) == [
        {"tool": "lookup", "input": {"name": "payments"}, "error": "KeyError: 'payments'"},
        {"tool": "in_stock", "input": {"product_number": "D-4410"}, "error": None},
    ]


def test_show_prints_each_call(log, capsys):
    def lookup(name):
        raise KeyError(name)

    tools.run([lookup], Call(id="c1", name="lookup", input={"name": "payments"}), show=True)
    tools.run([in_stock], Call(id="c2", name="in_stock", input={"product_number": "D-4410"}), show=True)
    assert capsys.readouterr().err.splitlines() == [
        "lookup: payments  -> KeyError: 'payments'",
        "in_stock: D-4410",
    ]


def test_nothing_found_is_a_text(log):
    result = tools.run([lambda query: []], Call(id="c1", name="<lambda>", input={"query": "x"}))
    assert result["content"] == "Nothing found."


def test_the_count_stops_while_the_old_pages_are_in_the_store(monkeypatch):
    from groundtruth import cards

    old = {"page": "team/on-call/falcon", "text": "Old."}
    monkeypatch.setattr(cards, "search", lambda question, team=False: [old])
    monkeypatch.setattr(cards, "agent_answer", lambda *args, **kwargs: pytest.fail("Claude was asked"))
    with pytest.raises(SystemExit) as stopped:
        cards.main()
    assert "rm -rf data/team/on-call" in str(stopped.value)


def test_the_count_adds_a_row_for_each_run(tmp_path, monkeypatch):
    from groundtruth import cards

    schedule = tmp_path / "schedule.csv"
    schedule.write_text('team,mon to thu,fri to sun\nFalcon,"Ann Lee, 1","Ann Lee, 1"\n')
    oncall = tmp_path / "oncall.txt"
    oncall.write_text("Ann Lee | Customers can't pay. Who do I call?\n")
    for name, path in {"SCHEDULE": schedule, "ONCALL": oncall, "RESULTS": tmp_path / "cards.json"}.items():
        monkeypatch.setattr(cards, name, path)
    monkeypatch.setattr(cards, "CALLS", tmp_path / "calls.jsonl")
    monkeypatch.setattr(cards, "TOOLS", tmp_path / "tools.jsonl")
    monkeypatch.setattr(cards, "search", lambda question, team=False: [])
    monkeypatch.setattr(cards, "agent_answer", lambda question, team=False: ("Call Ann Lee. [1]", [{"page": "lookup"}]))
    cards.main()
    cards.main()
    first, second = json.loads((tmp_path / "cards.json").read_text())
    assert first == second
    assert first["right"] == 1 and first["of"] == 1
    assert first["card"] == tools.card_of(tools.tools_for(True)[1])
