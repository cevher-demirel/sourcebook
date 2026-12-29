import json
from types import SimpleNamespace as Block

import pytest

import sourcebook.__main__ as app
from llm.client import NoText
from sourcebook.agent import loop, memory, tools, trace
from sourcebook.agent.memory import KEEP, MOST, Memory

USAGE = {"model": "claude-haiku-5-5", "usage": Block(input_tokens=100, output_tokens=10)}


@pytest.fixture(autouse=True)
def logs_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(trace, "TRACE", tmp_path / "trace.jsonl")
    monkeypatch.setattr(tools, "LOG", tmp_path / "tools.jsonl")


@pytest.fixture
def summaries(monkeypatch):
    asked = []

    def fake_ask(prompt, **options):
        asked.append(prompt)
        return f"Summary {len(asked)}.\n\nThe person is on the Raven team."

    monkeypatch.setattr(memory, "ask", fake_ask)
    return asked


def chat_of(questions: int) -> Memory:
    remembered = Memory()
    for n in range(1, questions + 1):
        remembered.remember(f"Question {n}?", f"Answer {n}.")
    return remembered


def test_remember_keeps_both_sides_without_the_numbers(summaries):
    remembered = Memory()
    remembered.remember("Who do I call?", "Call Paul Weiss [1], at 512-555-0103 [1] [2].")
    assert remembered.said == ["Person: Who do I call?", "Sourcebook: Call Paul Weiss, at 512-555-0103."]
    assert remembered.summary == ""


def test_up_to_most_messages_stay_word_for_word(summaries):
    remembered = chat_of(MOST // 2)
    assert len(remembered.said) == MOST
    assert summaries == []


def test_one_more_and_the_old_part_becomes_a_summary(summaries):
    questions = MOST // 2 + 1
    remembered = chat_of(questions)
    assert remembered.summary.startswith("Summary 1.")
    assert len(remembered.said) == KEEP
    assert remembered.said[-2:] == [f"Person: Question {questions}?", f"Sourcebook: Answer {questions}."]


def test_the_summary_gets_the_old_messages_and_my_prompt(summaries):
    remembered = chat_of(MOST // 2 + 1)
    prompt = summaries[0]
    assert prompt.startswith("<chat>\nPerson: Question 1?")
    assert all(text not in prompt for text in remembered.said)
    assert prompt.endswith(memory.PROMPT.read_text(encoding="utf-8"))


def test_the_next_summary_starts_from_the_last_one(summaries):
    remembered, n = Memory(), 0
    while len(summaries) < 2 and n < 50:
        n += 1
        remembered.remember(f"Question {n}?", f"Answer {n}.")
    assert len(summaries) == 2
    assert summaries[1].startswith("<chat>\nSummary 1.")


def test_a_summary_that_isnt_whole_changes_nothing(monkeypatch):
    def cut_off(prompt, **options):
        raise NoText("stop reason: max_tokens")

    monkeypatch.setattr(memory, "ask", cut_off)
    remembered = chat_of(MOST // 2 + 1)
    assert remembered.summary == ""
    assert len(remembered.said) == MOST + 2


def test_it_tries_again_after_the_next_answer(monkeypatch):
    tries = []

    def first_cut_off(prompt, **options):
        tries.append(prompt)
        if len(tries) == 1:
            raise NoText("stop reason: max_tokens")
        return "Summary."

    monkeypatch.setattr(memory, "ask", first_cut_off)
    remembered = chat_of(MOST // 2 + 2)
    assert len(tries) == 2
    assert remembered.summary == "Summary."
    assert len(remembered.said) == KEEP


def test_texts_are_the_summary_line_by_line_then_the_messages(summaries):
    remembered = chat_of(MOST // 2 + 1)
    assert remembered.texts() == ["Summary 1.", "The person is on the Raven team.", *remembered.said]
    assert Memory().texts() == []


def test_each_text_is_a_block_of_its_own():
    source = tools.as_source("our chat", "Person: Hi.", "Sourcebook: Hello.")
    assert [block["text"] for block in source["content"]] == ["Person: Hi.", "Sourcebook: Hello."]
    assert source["source"] == "our chat"
    assert source["citations"] == {"enabled": True}
    assert len(tools.as_source("page", "one text")["content"]) == 1


def says(text, source=None, quote=None):
    cites = [Block(source=source, cited_text=quote)] if source else []
    return Block(stop_reason="end_turn", content=[Block(type="text", text=text, citations=cites)], **USAGE)


@pytest.fixture
def claude(monkeypatch):
    sent = []

    def script(*replies):
        replies = list(replies)

        def fake_send(messages, **options):
            sent.append([dict(message) for message in messages])
            return replies.pop(0)

        monkeypatch.setattr(loop, "send", fake_send)
        return sent

    return script


def test_without_a_chat_the_question_goes_alone(claude):
    sent = claude(says("Hello."))
    loop.research("Who do I call?")
    assert sent[0][0] == {"role": "user", "content": "Who do I call?"}


def test_in_a_chat_the_first_message_has_three_parts(claude):
    sent = claude(says("Hello."))
    loop.research("What was the number again?", before=["Person: Who do I call?", "Sourcebook: Paul Weiss."])
    chat, prompt, question = sent[0][0]["content"]
    assert chat == tools.as_source("our chat", "Person: Who do I call?", "Sourcebook: Paul Weiss.")
    assert prompt == {"type": "text", "text": loop.OUR_CHAT.read_text(encoding="utf-8")}
    assert question == {"type": "text", "text": "What was the number again?"}


def test_the_trace_only_gets_my_question(claude, monkeypatch):
    claude(says("Hello."))
    written = []
    monkeypatch.setattr(trace, "write", lambda run, question, *rest, **numbers: written.append(question))
    loop.research("What was the number again?", before=["Person: Who do I call?"])
    assert written == ["What was the number again?"]


def test_the_chat_can_be_quoted_and_is_shown_as_our_chat(claude):
    claude(says("Your ticket is SHOP-4711.", "our chat", "Person: My ticket is SHOP-4711."))
    said, sources = app.agent_answer("What was my ticket?", memory=chat_of(1))
    assert said == "Your ticket is SHOP-4711. [1]"
    assert app.address(sources[0]["page"]) == "our chat"


def test_in_a_chat_an_answer_without_a_source_is_shown(claude):
    claude(says("Which team are you on?"), says("Which team are you on?"))
    assert app.agent_answer("Who's on call for my team?", memory=Memory()) == (
        f"Which team are you on?\n{app.NO_SOURCE}",
        [],
    )
    assert app.agent_answer("Who's on call for my team?") == (app.NOTHING, [])


def test_a_chat_shares_one_memory_and_enter_ends_it(monkeypatch, capsys):
    given = []

    def fake_research(question, team, show, ask, before=()):
        given.append((question, list(before), ask))
        return [("Paul Weiss, 512-555-0103.", [("on_call_today", "Paul Weiss, 512-555-0103")])]

    typed = iter(["Customers can't pay. Who do I call?", "What was the number again?", ""])
    monkeypatch.setattr(app, "research", fake_research)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(typed))
    app.chat(team=True)
    assert [question for question, _, _ in given] == ["Customers can't pay. Who do I call?", "What was the number again?"]
    assert given[0][1] == []
    assert given[1][1] == ["Person: Customers can't pay. Who do I call?", "Sourcebook: Paul Weiss, 512-555-0103."]
    assert all(ask is app.yes_or_no for _, _, ask in given)
    assert "[1] on_call_today (live, from the tool)" in capsys.readouterr().out


def test_chat_is_an_option(monkeypatch):
    started = []
    monkeypatch.setattr(app, "chat", lambda team: started.append(team))
    monkeypatch.setattr("sys.argv", ["sourcebook", "--team", "--chat"])
    app.main()
    assert started == [True]


def test_the_count_goes_through_my_memory(tmp_path, monkeypatch, summaries, capsys):
    from groundtruth import chats

    said = [[f"Question {n}?", f"Answer {n}."] for n in range(1, MOST // 2 + 2)]
    long_chats = tmp_path / "long_chats.json"
    asks = [["What is my ticket?", "SHOP-1"], ["Who do I call?", "Ann Lee"]]
    long_chats.write_text(json.dumps([{"team": "Falcon", "said": said, "asks": asks}]))
    monkeypatch.setattr(chats, "CHATS", long_chats)
    monkeypatch.setattr(chats, "RESULTS", tmp_path / "chats.json")
    monkeypatch.setattr(chats, "CALLS", tmp_path / "calls.jsonl")
    seen = []

    def fake_answer(question, team=False, memory=None):
        seen.append(memory.texts())
        return ("Your ticket is SHOP-1. [1]", [{"page": "our chat"}])

    monkeypatch.setattr(chats, "agent_answer", fake_answer)
    chats.main()
    assert all(texts[0] == "Summary 1." for texts in seen)
    assert "1 of 2" in capsys.readouterr().out
