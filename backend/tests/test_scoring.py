import pytest

from backend.evaluation import answer_instruction, score_answer


def _comparison(reference):
    return dict(questionType="comparison", referenceAnswer=reference, family="financial-charts",
                question="Which series reached a higher peak value?", diagram={}, configuration={})


@pytest.mark.parametrize("reply, status", [
    ("Alpha", "correct"), ("alpha.", "correct"), ("Series Alpha", "correct"),
    ("Beta", "incorrect"), ("Series Beta", "incorrect"), ("", "unscorable"),
])
def test_comparison_accepts_the_label_the_instruction_asks_for(reply, status):
    task = _comparison("Series Alpha")
    assert answer_instruction(task) == "Reply with Alpha or Beta only."
    assert score_answer(task, reply)[0] == status
