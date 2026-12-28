from types import SimpleNamespace as Block

import pytest

import sourcebook.__main__ as app
from groundtruth import three_ways
from llm.client import run_tool
from sourcebook import retrieve
from sourcebook.agent import loop

PAYMENTS = {"page": "team/services/payments", "text": "Payments is looked after by the Falcon team."}
FALCON = {"page": "team/on-call/falcon", "text": "On call for Falcon: Carmen Ortiz, 512-555-0143."}


def wants(*queries):
    calls = [
        Block(type="tool_use", id=f"call{n}", name="search_docs", input={"query": query})
        for n, query in enumerate(queries)
    ]
    return Block(stop_reason="tool_use", content=calls)


def says(text, source=None, quote=None):
    cites = [Block(source=source, cited_text=quote)] if source else []
    return Block(stop_reason="end_turn", content=[Block(type="text", text=text, citations=cites)])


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
        monkeypatch.setattr(loop, "search", fake_search)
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
        ),
        says("I can't find that."),
    )
    loop.research("Who do I call?", team=False)
    assert searched == []
    assert sent[1][-1]["content"][0]["is_error"] is True


def test_it_stops_after_eight_steps(claude):
    sent, _ = claude(*[wants(f"search {n}") for n in range(20)])
    with pytest.raises(loop.NoText):
        loop.research("Who looks after the parking garage?")
    assert len(sent) == loop.STEPS


def test_no_answer_after_eight_steps_means_nothing(monkeypatch):
    def endless(*args, **kwargs):
        raise loop.NoText("no answer after 8 steps")

    monkeypatch.setattr(app, "research", endless)
    assert app.agent_answer("Who looks after the parking garage?") == (app.NOTHING, [])


def test_every_chunk_goes_back_quotable():
    block = loop.with_citations(FALCON)
    assert block["type"] == "search_result"
    assert block["source"] == "team/on-call/falcon"
    assert block["citations"] == {"enabled": True}
    assert block["content"] == [{"type": "text", "text": FALCON["text"]}]


def test_an_error_in_a_tool_is_an_answer_too():
    call = Block(id="call0", name="search_docs", input={"query": "x"})

    def broken(query):
        raise ValueError("the store is closed")

    result = run_tool({"search_docs": broken}, call)
    assert result == {
        "type": "tool_result",
        "tool_use_id": "call0",
        "content": "Error: the store is closed",
        "is_error": True,
    }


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
    claude(Block(stop_reason="max_tokens", content=[Block(type="text", text="Call Carm", citations=[])]))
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
