"""Let the model ask your code which company an email domain belongs to."""
import csv
import json
import sys
from pathlib import Path

from llm.client import send

CUSTOMERS = Path("warmups/customers.csv")
MAX_TOKENS = 1024


def lookup_company(domain: str) -> dict:
    """Return the company on file, or say clearly that there isn't one."""
    with CUSTOMERS.open(encoding="utf-8", newline="") as f:
        table = {row["domain"]: row["company"] for row in csv.DictReader(f)}
    if domain in table:
        return {"ok": True, "company": table[domain]}
    return {
        "ok": False,
        "reason": f"No company on file for {domain}. The customer list has no entry for this domain.",
    }


TOOL = {
    "name": "lookup_company",
    "strict": True,
    "description": (
        "Looks up the company registered for an email domain in our customer list. "
        "Use it when an email gives an address but never names the sender's company. "
        "Don't use it when the text already names the company."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "domain": {
                "type": "string",
                "description": "The part of an email address after the @ sign, for example example.com.",
            }
        },
        "required": ["domain"],
        "additionalProperties": False,
    },
}

EMAILS = {
    "marcus": """Thanks for the call today. Let's pick this up next week.

Marcus Lindahl
marcus.lindahl@hmg-shipping.example""",
    "priya": """Can you send the integration docs over?

Priya Raman
priya.raman@northwindtools.example""",
    "farah": """Thanks, talk soon.

Farah Aziz
Customer Success Lead, Lanternworks
farah.aziz@lanternworks.example""",
}


def question(name: str) -> str:
    return f"Which company does the sender of this email work for?\n<email>\n{EMAILS[name]}\n</email>"


def answer(block) -> dict:
    """Run the tool the model asked for, and wrap the result with its ticket number."""
    found = lookup_company(**block.input)
    return {
        "type": "tool_result",
        "tool_use_id": block.id,
        "content": json.dumps(found),
        "is_error": not found["ok"],
    }


def ask_with_tool(name: str) -> list[dict]:
    """One round trip. Returns every message."""
    messages = [{"role": "user", "content": question(name)}]
    resp = send(messages, max_tokens=MAX_TOKENS, tools=[TOOL])
    messages.append({"role": "assistant", "content": resp.content})
    if resp.stop_reason == "tool_use":
        results = [answer(b) for b in resp.content if b.type == "tool_use"]
        messages.append({"role": "user", "content": results})
        resp = send(messages, max_tokens=MAX_TOKENS, tools=[TOOL])
        messages.append({"role": "assistant", "content": resp.content})
    return messages


def show(messages: list[dict]) -> None:
    """Print who said what, one block per line."""
    for i, m in enumerate(messages, 1):
        print(f"\n[{i}] {m['role']}")
        content = m["content"]
        if isinstance(content, str):
            print(f"  text: {content[:100]}")
            continue
        for b in content:
            b = b if isinstance(b, dict) else b.model_dump()
            if b["type"] == "text":
                print(f"  text: {b['text'][:200]}")
            elif b["type"] == "thinking":
                print("  thinking: (hidden)")
            elif b["type"] == "tool_use":
                print(f"  tool_use: {b['name']} {b['input']}  id={b['id']}")
            elif b["type"] == "tool_result":
                flag = "  is_error=True" if b.get("is_error") else ""
                print(f"  tool_result: {b['content']}  id={b['tool_use_id']}{flag}")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(f"\n===== {name} =====")
        show(ask_with_tool(name))
