from types import SimpleNamespace

from groundtruth import worth
from llm.client import NoText
from warmups.compare import PRICES

MODEL = next(iter(PRICES))


def reply(tokens):
    return SimpleNamespace(model=MODEL, usage=SimpleNamespace(input_tokens=tokens, output_tokens=0))


def test_every_call_of_an_answer_is_in_its_price(monkeypatch):
    call = worth.counted(lambda request: (reply(request["tokens"]), 1, 0.1))

    def pick(question, team):
        call({"tokens": 1_000_000})
        return "agent"

    def fake_agent(question, team=False):
        call({"tokens": 1_000_000})
        return "Call Ann Lee. [1]", [{"page": "on_call_today", "quote": "Ann Lee"}]

    monkeypatch.setitem(worth.WAYS, "agent", fake_agent)
    got = worth.one_answer(("who is on call?", "Ann Lee", "Who do I call?", pick))
    assert got["right"]
    assert got["way"] == "agent"
    assert got["cents"] == round(2 * PRICES[MODEL][0] * 100, 4)


def test_an_answer_that_was_cut_off_is_wrong_but_costs_money(monkeypatch):
    call = worth.counted(lambda request: (reply(1_000_000), 1, 0.1))

    def cut_off(question, team=False):
        call({})
        raise NoText("max_tokens")

    monkeypatch.setitem(worth.WAYS, "search", cut_off)
    got = worth.one_answer(("one question", [{"concepts/pods"}], "What is a pod?", lambda *_: "search"))
    assert not got["right"]
    assert got["cents"] > 0


def test_wrong_answers_are_in_the_price_of_the_right_ones():
    answers = [{"right": n < 2, "cents": 0.05, "seconds": 2.0} for n in range(20)]
    assert "2 of 20" in worth.row("search", answers)
    assert "50.0 cents" in worth.row("search", answers)


def test_without_a_right_answer_there_is_no_price():
    assert "cents" not in worth.row("search", [{"right": False, "cents": 0.05, "seconds": 2.0}])
