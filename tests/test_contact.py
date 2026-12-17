from warmups.contact import Contact


def contact_with_phone(phone: str | None) -> Contact:
    return Contact(name="Greta Lindqvist", title=None, company=None, email=None, phone=phone)


def test_extension_alone_is_not_a_phone():
    assert contact_with_phone("ext. 4417").phone is None


def test_full_number_survives():
    assert contact_with_phone("+47 915 55 012").phone == "+47 915 55 012"
