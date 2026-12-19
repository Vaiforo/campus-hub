from unittest.mock import Mock, patch

import pytest

pytest.importorskip("ragas")
from campushub.assistant.evaluation import SETTINGS, judge, retry_judges


def test_retry_invalid_verdict():
    row = dict(question="Q", reference="R", answer="A", errors={})
    llm = Mock()
    llm.chat.side_effect = [
        '{"score":true,"explanation":"ok"}',
        '{"score":3,"explanation":"ok"}',
        'Оценка: {"score":"1","explanation":"Частично."}',
    ]
    assert judge(llm, row) == {"score": 1, "explanation": "Частично."}
    assert not row["errors"]


def test_retry_only_missing_judges():
    row = dict(question="Q", reference="R", answer="A", errors={}, judge=None)
    llm = Mock()
    llm.chat.return_value = '{"score":0,"explanation":" "}'
    assert judge(llm, row) is None
    assert "explanation" in row["errors"]["judge"]
    completed = dict(row, judge={"score": 2, "explanation": "Верно."}, errors={})
    with patch("campushub.assistant.evaluation.Evaluator.chat") as chat:
        chat.return_value = '{"score":0,"explanation":"Ошибка."}'
        retry_judges({"rows": [row, completed], "settings": SETTINGS})
        chat.assert_called_once()
    assert row["judge"]["score"] == 0
    assert not row["errors"]
    assert completed["judge"]["score"] == 2
