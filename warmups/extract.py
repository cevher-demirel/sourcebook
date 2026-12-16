"""One email in, from a file or standard input; one validated contact record out, as JSON."""
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from llm.client import send
from warmups.company_tool import TOOL, answer
from warmups.contact import PROMPT, Contact, settings

MAX_ROUNDS = 3
MIN_PHONE_DIGITS = 7
FLAGS = Path("logs/flags.jsonl")


class NoRecord(Exception):
    """The model never finished a record."""


def read_email(args: list[str]) -> tuple[str, str]:
    """The email and a label for it: from the file named on the command line, or standard input."""
    if args:
        return args[0], Path(args[0]).read_text(encoding="utf-8")
    return "stdin", sys.stdin.read()


def extract(email: str) -> Contact:
    """Send the email, answer the model's lookups, and return the record it finishes with."""
    messages = [{"role": "user", "content": PROMPT["user_template"].format(email=email)}]
    for _ in range(MAX_ROUNDS):
        resp = send(
            messages,
            max_tokens=PROMPT["max_tokens"],
            model=PROMPT["model"],
            tools=[TOOL],
            **settings(),
        )
        if resp.stop_reason in ("max_tokens", "refusal"):
            raise NoRecord(resp.stop_reason)
        if resp.stop_reason != "tool_use":
            text = "".join(b.text for b in resp.content if b.type == "text")
            return Contact.model_validate_json(text)
        messages.append({"role": "assistant", "content": resp.content})
        messages.append({"role": "user", "content": [answer(b) for b in resp.content if b.type == "tool_use"]})
    raise NoRecord(f"still asking for a tool at the cap of {MAX_ROUNDS}")


def check(contact: Contact) -> list[tuple[str, str]]:
    """Flag fields that can't be right. Flags only, never fixes."""
    flags = []
    if contact.email is not None:
        domain = contact.email.partition("@")[2]
        if contact.email.count("@") != 1 or "." not in domain:
            flags.append(("email", "needs one @ and a dotted domain"))
    if contact.phone is not None:
        digits = sum(ch.isdigit() for ch in contact.phone)
        if digits < MIN_PHONE_DIGITS:
            flags.append(("phone", f"{digits} digits, needs at least {MIN_PHONE_DIGITS}"))
    return flags


def log_flag(label: str, field: str, value: str | None, why: str) -> None:
    FLAGS.parent.mkdir(exist_ok=True)
    row = {"ts": datetime.now(UTC).isoformat(), "input": label, "field": field, "value": value, "why": why}
    with FLAGS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def main() -> None:
    label, email = read_email(sys.argv[1:])
    try:
        contact = extract(email)
    except NoRecord as exc:
        print(f"no record: {exc}", file=sys.stderr)
        sys.exit(1)
    for field, why in check(contact):
        print(f"flag {field}: {why}", file=sys.stderr)
        log_flag(label, field, getattr(contact, field), why)
    print(contact.model_dump_json())


if __name__ == "__main__":
    main()
