from warmups.accuracy import misses, norm


def test_norm_ignores_case_and_spacing():
    assert norm("  POLARIS   Rail ") == norm("Polaris Rail")


def test_norm_keeps_null():
    assert norm(None) is None


def test_misses_names_only_the_wrong_fields():
    label = {"name": "Ingrid Halvorsen", "title": None, "company": "Fjordline Data", "email": None, "phone": "+47 915 55 012"}
    record = {"name": "INGRID HALVORSEN", "title": None, "company": "Fjordline Data", "email": None, "phone": "+47 21 55 50 10"}
    assert misses(record, label) == ["phone"]
