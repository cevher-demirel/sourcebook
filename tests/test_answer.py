from sourcebook.__main__ import NOTHING, address, footnotes

PAGES = [
    "concepts/workloads/pods/pod-lifecycle",
    "concepts/workloads/pods/pod-termination",
    "concepts/workloads/pods/_index",
]


def test_numbers_follow_first_use_not_position():
    said, sources = footnotes([("A.", [(2, "x")]), (" B.", [(0, "y")])], PAGES)
    assert said == "A. [1] B. [2]"
    assert [source["page"] for source in sources] == [PAGES[2], PAGES[0]]


def test_the_same_words_keep_their_number():
    said, sources = footnotes([("A.", [(1, "same  words\n")]), (" B.", [(1, "same words")])], PAGES)
    assert said == "A. [1] B. [1]"
    assert len(sources) == 1


def test_two_sources_smaller_number_first():
    said, _ = footnotes([("A.", [(0, "x")]), (" B.", [(1, "y"), (0, "x")])], PAGES)
    assert said == "A. [1] B. [1] [2]"


def test_no_source_no_answer():
    assert footnotes([("Linus Torvalds.", [])], PAGES) == (NOTHING, [])


def test_address_of_a_page_and_of_a_folder_index():
    assert address(PAGES[0]) == "https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/"
    assert address(PAGES[2]) == "https://kubernetes.io/docs/concepts/workloads/pods/"
