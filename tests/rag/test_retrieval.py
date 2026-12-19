import pytest

pytest.importorskip("rank_bm25")
from campushub.assistant import QUESTIONS, retrieve


@pytest.mark.parametrize("case_id, required", [
    ("posts-3", {"Locust", "Stages"}),
    ("posts-4", {"Checks", "Thresholds"}),
])
def test_three_chunks_cover_both_parts(case_id, required):
    question = next(q["question"] for q in QUESTIONS if q["id"] == case_id)
    first = retrieve(question, 1)
    three = retrieve(question, 3)
    assert first == three[:1]
    assert len(three) == 3
    assert required <= {chunk["title"] for chunk in three}


def test_unknown_terms_do_not_return_unrelated_sources():
    assert retrieve("Орбитальные телескопы", 3) == []
