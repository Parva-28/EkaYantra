import pytest

from backend.evaluation import answer_instruction, score_answer


def _comparison(reference):
    return dict(questionType="comparison", referenceAnswer=reference, family="financial-charts",
                question="Which series reached a higher peak value?", diagram={}, configuration={})


def _label_task(kind="air-highest", reference="A"):
    return dict(questionType=kind, referenceAnswer=reference, family="air-stations",
                question="Which reporting station is in the highest category shown?", diagram={}, configuration={})


def test_a_paragraph_of_reasoning_is_not_a_label_answer_even_if_it_ends_with_the_right_letter():
    reasoning = "Station A is 21, B is 18 and C is 63, so the highest category is the one marked C, but let me check again. The answer is A."

    assert score_answer(_label_task(), "A")[0] == "correct"
    assert score_answer(_label_task(), "Station B")[0] == "incorrect"
    assert score_answer(_label_task(), reasoning)[0] == "unscorable"
    assert score_answer(_label_task(reference="C"), reasoning)[0] == "unscorable"
    # The 16-diagram benchmark grades a leading Yes or No, but not one the reply then contradicts.
    from backend.comparison import CONTROLLED_MODE
    benchmark = dict(questionType="reachability", referenceAnswer="Yes", family="network-diagrams",
                     misconceptionAnswers=[], configuration=dict(mode=CONTROLLED_MODE))
    assert score_answer(benchmark, "Yes, there is no break on the path.")[0] == "correct"
    assert score_answer(benchmark, "**Yes**")[0] == "correct"
    assert score_answer(benchmark, "Yes. Actually, No.")[0] == "unscorable"
    assert score_answer(benchmark, "No. Wait, yes.")[0] == "unscorable"


def test_a_sentence_is_a_format_failure_whether_or_not_it_names_the_right_object():
    task = dict(questionType="relative-position", referenceAnswer="Teal Diamond", family="object-scenes",
                question="Which object is positioned farthest to the bottom?", diagram={}, configuration={})

    assert score_answer(task, "Teal Diamond")[0] == "correct"
    assert score_answer(task, "teal diamond.")[0] == "correct"
    assert score_answer(task, "Red Diamond")[0] == "incorrect"  # a bare label, wrong
    assert score_answer(task, "The lowest object is the Teal Diamond.")[0] == "unscorable"
    assert score_answer(task, "The lowest object is the Red Diamond.")[0] == "unscorable"


def test_free_form_scene_answers_are_not_limited_by_the_label_rule():
    from backend.described_scenes import SCENE_MODE
    reference = "a tall brick lighthouse standing on a rocky cliff above a calm sea at sunset with two small boats"
    task = dict(questionType=SCENE_MODE, referenceAnswer=reference, family="object-scenes",
                question="Describe the main landmark in the picture.", diagram={}, configuration={})

    assert len(reference) > 80
    assert score_answer(task, reference)[0] == "correct"

    # A descriptive reply counts when it reaches the reviewed answer and offers nothing competing with it.
    def grade(question, answer, reply):
        return score_answer(dict(task, question=question, referenceAnswer=answer), reply)[0]
    person = "Is the person male or female?"
    assert grade(person, "female", "Based on their appearance, they appear to be female. They have long hair.") == "correct"
    assert grade(person, "female", "The person appears to be male.") == "incorrect"  # "male" never matches inside "female"
    assert grade(person, "female", "A woman is sitting on the bench.") == "correct"  # synonyms count
    assert grade(person, "female", "A woman sitting next to a man.") == "incorrect"
    assert grade("Who is on the bench?", "woman", "A girl is on the bench.") == "incorrect"  # narrower is not the same
    for hedge in ("It could be male or female.", "The person is not female.", "Maybe female.", "Female, or possibly male."):
        assert grade(person, "female", hedge) == "incorrect", hedge
    shirt = "What colour t-shirt is the boy wearing?"
    assert grade(shirt, "Yellow", "The boy has a full sleeve yellow t-shirt.") == "correct"
    assert grade(shirt, "Yellow", "A yellow and blue t-shirt.") == "incorrect"
    assert grade(shirt, "Yellow", "The t-shirt isn't yellow, it is green.") == "incorrect"
    dogs = "How many dogs are in the picture?"
    assert grade(dogs, "2", "There are two dogs on the grass.") == "correct"
    assert grade(dogs, "2", "I count 2 dogs, maybe 3.") == "incorrect"


@pytest.mark.parametrize("reply, status", [
    ("Alpha", "correct"), ("alpha.", "correct"), ("Series Alpha", "correct"),
    ("Beta", "incorrect"), ("Series Beta", "incorrect"), ("", "unscorable"),
])
def test_comparison_accepts_the_label_the_instruction_asks_for(reply, status):
    task = _comparison("Series Alpha")
    assert answer_instruction(task) == "Reply with Alpha or Beta only."
    assert score_answer(task, reply)[0] == status
