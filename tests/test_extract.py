import os
from pathlib import Path

import pytest

from warmups.contact import Contact
from warmups.extract import extract

pytestmark = pytest.mark.skipif(
    not os.getenv("ANTHROPIC_API_KEY"), reason="calls the real model, needs an API key"
)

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


def test_missing_phone_is_none():
    contact = extract(Path("samples/farah.txt").read_text(encoding="utf-8"))
    assert contact.phone is None


@pytest.mark.parametrize("label", SIGNATURES)
def test_signature_gives_a_contact(label):
    assert isinstance(extract(SIGNATURES[label]), Contact)
