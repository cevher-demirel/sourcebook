from types import SimpleNamespace as Block

import pytest

import sourcebook.__main__ as app
from groundtruth import three_ways
from sourcebook import retrieve
from sourcebook.agent import loop, tools, trace

PAYMENTS = {"page": "team/services/payments", "text": "Payments is looked after by the Falcon team."}
FALCON = {"page": "team/on-call/falcon", "text": "On call for Falcon: Carmen Ortiz, 512-555-0143."}
USAGE = {"model": "claude-haiku-5-5", "usage": Block(input_tokens=100, output_tokens=10)}


def wants(*queries):
    calls = [
        Block(type="tool_use", id=f"call{n}", name="search_docs", input={"query": query})
        for n, query in enumerate(queries)
    ]
    return Block(stop_reason="tool_use", content=calls, **USAGE)


def says(text, source=None, quote=None):
    cites = [Block(source=source, cited_text=quote)] if source else []
    return Block(stop_reason="end_turn", content=[Block(type="text", text=text, citations=cites)], **USAGE)


@pytest.fixture(autouse=True)
def logs_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(trace, "TRACE", tmp_path / "trace.jsonl")
    monkeypatch.setattr(tools, "LOG", tmp_path / "tools.jsonl")


@pytest.fixture
def claude(monkeypatch):
    sent, searched = [], []

    def script(*replies):
        replies = list(replies)

        def fake_send(messages, **options):
            sent.append([dict(message) for message in messages])
            return replies.pop(0)

        def fake_search(query, team=False):
            searched.append((query, team))
            return [FALCON] if "Falcon" in query else [PAYMENTS]

        monkeypatch.setattr(loop, "send", fake_send)
        monkeypatch.setattr(tools, "search", fake_search)
        return sent, searched

    return script


def test_the_second_search_uses_a_name_from_the_first(claude):
    sent, searched = claude(
        wants("customers can't pay on-call"),
        wants("Falcon team on call"),
        says("Call Carmen Ortiz.", "team/on-call/falcon", "Carmen Ortiz, 512-555-0143"),
    )
    parts = loop.research("Customers can't pay. Who do I call?", team=True)
    assert [query for query, _ in searched] == ["customers can't pay on-call", "Falcon team on call"]
    assert parts == [("Call Carmen Ortiz.", [("team/on-call/falcon", "Carmen Ortiz, 512-555-0143")])]
    assert len(sent) == 3


def test_two_searches_in_one_turn_go_back_together(claude):
    sent, _ = claude(wants("payments", "Falcon"), says("Carmen Ortiz.", "team/on-call/falcon", "Carmen Ortiz"))
    loop.research("Who do I call?", team=True)
    last = sent[1][-1]
    assert last["role"] == "user"
    assert [result["tool_use_id"] for result in last["content"]] == ["call0", "call1"]


def test_the_team_flag_is_mine_not_claudes(claude):
    _, searched = claude(wants("Falcon team"), says("I can't find that."))
    loop.research("Who do I call?", team=False)
    assert searched == [("Falcon team", False)]


def test_claude_cannot_open_the_team_pages(claude):
    sent, searched = claude(
        Block(
            stop_reason="tool_use",
            content=[Block(type="tool_use", id="call0", name="search_docs", input={"query": "Falcon", "team": True})],
            **USAGE,
        ),
        says("I can't find that."),
    )
    loop.research("Who do I call?", team=False)
    assert searched == []
    assert sent[1][-1]["content"][0]["is_error"] is True


def test_the_last_step_is_the_last_call(claude):
    most = loop.LIMITS["steps"]
    sent, _ = claude(*[wants(f"search {n}") for n in range(most - 1)], says("What I found so far."))
    loop.research("Who looks after the parking garage?")
    assert len(sent) == most


def test_no_answer_after_eight_steps_means_nothing(monkeypatch):
    def endless(*args, **kwargs):
        raise loop.NoText("no answer after 8 steps")

    monkeypatch.setattr(app, "research", endless)
    assert app.agent_answer("Who looks after the parking garage?") == (app.NOTHING, [])


def test_numbers_follow_pages_and_keep_the_same_words():
    parts = [
        ("Falcon looks after payments.", [("team/services/payments", "the Falcon team")]),
        (" Call Carmen.", [("team/on-call/falcon", "Carmen Ortiz"), ("team/services/payments", "the Falcon team")]),
    ]
    said, sources = app.numbered(parts)
    assert said == "Falcon looks after payments. [1] Call Carmen. [1] [2]"
    assert [source["page"] for source in sources] == ["team/services/payments", "team/on-call/falcon"]


def test_a_team_page_has_no_kubernetes_address():
    assert app.address("team/on-call/falcon") == "team/on-call/falcon"
    assert app.address("concepts/workloads/pods/_index") == "https://kubernetes.io/docs/concepts/workloads/pods/"
    assert app.address("lookup") == "lookup (live, from the tool)"


def test_keyword_search_hides_team_pages_without_team(monkeypatch):
    from rank_bm25 import BM25Okapi

    texts = ["falcon payments on call", "pods run containers", "a node runs pods", "labels select pods"]
    ids = ["team/on-call/falcon#0", "concepts/pods#0", "concepts/nodes#0", "concepts/labels#0"]
    index = (ids, ["team", "public", "public", "public"], BM25Okapi([text.split() for text in texts]))
    monkeypatch.setattr(retrieve, "keyword_index", lambda: index)
    assert "team/on-call/falcon#0" not in retrieve.keyword("falcon", team=False)
    assert "team/on-call/falcon#0" in retrieve.keyword("falcon", team=True)


def test_oncall_lines_and_a_name_in_the_answer():
    rows = three_ways.read_oncall("# a note\nCarmen Ortiz | Customers can't pay. Who do I call?\n\n")
    assert rows == [("Carmen Ortiz", "Customers can't pay. Who do I call?")]
    assert three_ways.is_right("Carmen Ortiz", "Call Carmen Ortiz. [1]", [])
    assert not three_ways.is_right("Carmen Ortiz", "Call the Falcon team. [1]", [])


def test_an_unknown_option_stops_sourcebook(monkeypatch):
    monkeypatch.setattr("sys.argv", ["sourcebook", "--teams", "Who do I call?"])
    with pytest.raises(SystemExit):
        app.main()


def test_an_answer_that_was_cut_off_is_no_answer(claude):
    claude(Block(stop_reason="max_tokens", content=[Block(type="text", text="Call Carm", citations=[])], **USAGE))
    with pytest.raises(loop.NoText):
        loop.research("Customers can't pay. Who do I call?", team=True)


def test_the_flags_stay_out_of_the_question(monkeypatch, capsys):
    asked = []

    def fake_agent(question, team=False, show=False):
        asked.append((question, team, show))
        return "Call Carmen Ortiz. [1]", [{"page": "team/on-call/falcon", "quote": "Carmen Ortiz"}]

    monkeypatch.setattr(app, "agent_answer", fake_agent)
    monkeypatch.setattr("sys.argv", ["sourcebook", "--team", "--agent", "Customers", "can't", "pay."])
    app.main()
    assert asked == [("Customers can't pay.", True, True)]
    assert "team/on-call/falcon" in capsys.readouterr().out


def test_the_schedule_is_a_tool_only_with_team(monkeypatch):
    offered = []

    def fake_send(messages, **options):
        offered.append([card["name"] for card in options["tools"]])
        return says("I can't find that.")

    monkeypatch.setattr(loop, "send", fake_send)
    loop.research("Who do I call?", team=False)
    loop.research("Who do I call?", team=True)
    assert offered == [["search_docs"], [tool.__name__ for tool in tools.tools_for(True)]]
    assert len(offered[1]) == 3


def test_after_a_wrong_name_claude_can_try_again(claude, monkeypatch):
    def lookup(name):
        return {"Falcon": "Carmen Ortiz, 512-555-0143"}[name]

    search_docs = tools.tools_for(True)[0]
    monkeypatch.setattr(loop, "tools_for", lambda team: [search_docs, lookup])
    asking = [
        Block(stop_reason="tool_use", content=[Block(type="tool_use", id=f"call{n}", name="lookup", input={"name": name})], **USAGE)
        for n, name in enumerate(["payments", "Falcon"])
    ]
    sent, _ = claude(*asking, says("Call Carmen Ortiz.", "lookup", "Carmen Ortiz, 512-555-0143"))
    parts = loop.research("Customers can't pay. Who do I call?", team=True)
    first, second = sent[1][-1]["content"][0], sent[2][-1]["content"][0]
    assert first["is_error"] is True and "payments" in first["content"]
    assert "Carmen Ortiz" in second["content"][0]["content"][0]["text"]
    assert parts == [("Call Carmen Ortiz.", [("lookup", "Carmen Ortiz, 512-555-0143")])]
