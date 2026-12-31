"""The tests that came with helpdesk.py. All of them are green. Nothing here calls Claude."""

import asyncio
import importlib
import json
import sys
from types import SimpleNamespace

import pytest
from anthropic.resources.messages import Messages
from anthropic.types import Message
from mcp import Client
from mcp.server import MCPServer

PAY = "# Salary\n\n## When it comes\n\nYou get your salary on the 25th.\n"
COFFEE = "# Coffee\n\n## The display\n\nE-41 means that the pump is broken.\n"
STOCK = "item,left\nkeyboard,11\nmonitor 27,4\nheadset,0\noffice chair,2\n"
PLACES = {"search": 0, "left": 1, "order": 2}  # the program's three tools, in this order


@pytest.fixture
def desk(monkeypatch, tmp_path, capsys):
    """desk("Is a keyboard left?", ("left", "keyboard"), "Yes, 11.") asks the help desk.

    After the question comes what my pretend Claude does, one thing after the other. It can use a
    tool: ("search", "salary"), ("left", "keyboard") or ("order", "keyboard", "Ada"). A text is
    its answer, and then it's finished. typed="y" is what the person types if the program asks
    them something. Without it, nobody is there to answer.

    You get back:
    said     the answer
    orders   what was ordered, like ["keyboard for Ada"]
    results  what the tools gave back to Claude, one text for each call
    got      everything that Claude got with its last call, as one text
    screen   what was printed

    desk.next(...) works like desk(...), but it's another person while the program keeps running.
    desk.check("11 | Is a keyboard left?", ...) runs the program's own check with these questions.
    desk.for_others() has the tools that other AI apps get, with what each one says about itself."""
    asked, plan, answers = [], [], []

    def create(self, **request):
        request = json.loads(json.dumps(request, default=lambda block: block.to_dict()))
        asked.append(request)
        turn = plan.pop(0) if plan else "That's all."
        stop, block = "end_turn", {"type": "text", "text": turn}
        if not isinstance(turn, str):
            which, *words = turn
            card = request["tools"][PLACES[which]]
            wants = dict(zip(card["input_schema"]["properties"], words, strict=False))
            stop, block = "tool_use", {"type": "tool_use", "name": card["name"], "input": wants}
            block["id"] = f"call_{len(asked)}"
        reply = {"id": "msg_1", "type": "message", "role": "assistant", "content": [block]}
        reply |= {"model": "claude-haiku-5-5", "stop_reason": stop, "stop_sequence": None}
        usage = {"input_tokens": 1000, "output_tokens": 100}
        return Message.model_validate(reply | {"usage": usage})

    def types(prompt=""):
        print(prompt)
        if not answers:
            raise EOFError
        return answers.pop(0)

    for name, text in {"pay": PAY, "coffee": COFFEE}.items():
        (tmp_path / f"samples/handbook/{name}.md").parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f"samples/handbook/{name}.md").write_text(text)
    (tmp_path / "samples/stock.csv").write_text(STOCK)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Messages, "create", create)
    monkeypatch.setattr("builtins.input", types)
    monkeypatch.delitem(sys.modules, "warmups.helpdesk", raising=False)
    program = importlib.import_module("warmups.helpdesk")

    def happens(do, turns, typed):
        asked.clear(), plan.clear(), answers.clear(), capsys.readouterr()
        plan.extend(turns)
        answers.extend(typed.split())
        said = do()
        messages = asked[-1]["messages"] if asked else []
        blocks = [one for m in messages if isinstance(m["content"], list) for one in m["content"]]
        results = [str(one["content"]) for one in blocks if one["type"] == "tool_result"]
        log = tmp_path / "logs/orders.txt"
        lines = log.read_text().splitlines() if log.exists() else []
        run = SimpleNamespace(said=said, results=results, got=json.dumps(messages))
        run.orders = [line.split(" ", 1)[1] for line in lines]  # without the date
        run.screen = capsys.readouterr().out
        return run

    def desk(question, *turns, typed=""):
        return happens(lambda: program.answer(question), turns, typed)

    def check(questions, *turns):
        (tmp_path / "samples/helpdesk_questions.txt").write_text(questions + "\n")
        return happens(program.check, turns, "")

    def for_others():
        servers = []
        monkeypatch.setattr(MCPServer, "run", lambda self, *args, **more: servers.append(self))
        program.serve()

        async def ask():
            async with Client(servers[0]) as app:
                return (await app.list_tools()).tools

        return {card.name: card.description for card in asyncio.run(ask())}

    desk.next, desk.check, desk.for_others = desk, check, for_others
    return desk


def test_it_answers_from_the_handbook(desk):
    run = desk("When do I get my salary?", ("search", "salary"), "On the 25th.")
    assert "25th" in run.results[0] and run.said == "On the 25th."


def test_it_says_how_many_are_left(desk):
    run = desk("How many keyboards are left?", ("left", "keyboard"), "There are 11.")
    assert "11" in run.results[0] and run.said == "There are 11."


def test_it_orders(desk):
    run = desk("I'm Ada. I need a keyboard.", ("order", "keyboard", "Ada"), "Done.", typed="y")
    assert run.orders == ["keyboard for Ada"]


def test_the_check_counts(desk):
    run = desk.check("11 | How many keyboards are left?", ("left", "keyboard"), "There are 11.")
    assert "1 of 1" in run.screen


def test_nobody_says_yes_so_nothing_is_ordered(desk):
    run = desk("I'm Ada. A keyboard, please.", ("order", "keyboard", "Ada"), "I couldn't order it.")
    assert run.orders == []
