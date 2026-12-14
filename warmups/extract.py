"""Messy signatures in, validated Contact records out, with flags for what code can check."""
import json
from datetime import UTC, datetime
from pathlib import Path

from llm.client import ask
from warmups.contact import PROMPT, Contact, settings

MIN_PHONE_DIGITS = 7
FLAGS = Path("logs/flags.jsonl")

SIGNATURES = {
    "no phone": """Thanks, talk soon.

Farah Aziz
Customer Success Lead, Orbitline
farah.aziz@orbitline.example""",
    "extension only": """See you at the workshop.

Greta Lindqvist
Office Manager, Brennholt AB
greta.lindqvist@brennholt.example
ext. 4417""",
    "typo in address": """Happy to help with the rollout.

Mateo Rossi
Solutions Architect, Quillcraft
mateo.rossi@quillcraft,example
+39 02 5555 0172""",
    "two numbers": """Call whichever works.

Ingrid Halvorsen
Head of IT, Fjordline Data
ingrid.halvorsen@fjordline.example
Office: +47 21 55 50 10 | Mobile: +47 915 55 012""",
    "forwarded thread": """Sam, please add Marcus to the CRM.
Lena

---------- Forwarded message ----------
From: Marcus Webb <marcus.webb@finchleygroup.example>

Hi Lena, Chloe below is our old contact, but please deal with me from now on.
Marcus

> On Tue, Chloe Bennett wrote:
> Looking forward to the renewal call.
>
> Chloe Bennett
> Account Director, Finchley Group
> chloe.bennett@finchleygroup.example
> +44 20 7946 0321""",
}


def extract(email: str) -> Contact:
    reply = ask(
        f"<email>\n{email}\n</email>",
        max_tokens=PROMPT["max_tokens"],
        model=PROMPT["model"],
        **settings(),
    )
    return Contact.model_validate_json(reply)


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
    for label, email in SIGNATURES.items():
        print(f"\n--- {label} ---")
        contact = extract(email)
        print(contact)
        for field, why in check(contact):
            print(f"  FLAG {field}: {why}")
            log_flag(label, field, getattr(contact, field), why)


if __name__ == "__main__":
    main()
