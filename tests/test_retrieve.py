from sourcebook.retrieve import rrf, tokenize


def test_tokenize_keeps_a_code_whole():
    assert tokenize("Error E-404 on login!") == ["error", "e-404", "on", "login"]


def test_rrf_first_in_one_list_fourth_in_the_other():
    totals = dict(rrf([["x", "a", "b", "c"], ["a", "b", "c", "x"]]))
    assert round(totals["x"], 4) == 0.032


def test_rrf_order_from_the_guide():
    fused = rrf([["A", "B", "D"], ["D", "A", "C"]])
    assert [chunk_id for chunk_id, _ in fused] == ["A", "D", "B", "C"]
