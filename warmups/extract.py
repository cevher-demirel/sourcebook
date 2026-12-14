"""Messy signatures in, validated Contact records out."""
from llm.client import ask
from warmups.contact import PROMPT, Contact, settings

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


def main() -> None:
    for label, email in SIGNATURES.items():
        print(f"\n--- {label} ---")
        print(extract(email))


if __name__ == "__main__":
    main()
