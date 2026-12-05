from backend import judge_summary


def _row(group, **models):
    return dict(family="f", questionType="q", group=group, models=models, majorityBaseline=2, tasks=4)


def _stats(correct, graded):
    return dict(correct=correct, graded=graded)


def _report(rows, totals):
    return dict(rows=rows, totals=totals)


def test_partial_models_are_never_ranked_against_complete_ones():
    rows = [_row("Read charts", big=_stats(10, 10), small=_stats(5, 10)) for _ in range(3)]
    rows.append(_row("Read charts", big=_stats(10, 10)))  # small never ran this one
    report = _report(rows, {"big": _stats(40, 40), "small": _stats(15, 30)})

    names, shared = judge_summary.common(report)

    assert names == ["big", "small"]
    assert len(shared) == 3


def test_models_with_too_few_shared_answers_are_dropped():
    rows = [_row("Read charts", big=_stats(4, 4), tiny=_stats(2, 4)) for _ in range(2)]
    rows += [_row("Read charts", big=_stats(4, 4)) for _ in range(10)]
    report = _report(rows, {"big": _stats(48, 48), "tiny": _stats(4, 8)})

    names, _ = judge_summary.common(report)

    assert names == ["big"]


def test_a_half_finished_model_cannot_shrink_the_comparison_of_complete_ones():
    rows = [_row("Read charts", a=_stats(9, 10), b=_stats(7, 10), partial=_stats(5, 10)) for _ in range(3)]
    rows += [_row("Read charts", a=_stats(9, 10), b=_stats(7, 10)) for _ in range(9)]
    report = _report(rows, {"a": _stats(108, 120), "b": _stats(84, 120), "partial": _stats(15, 30)})

    names, shared = judge_summary.common(report)

    assert names == ["a", "b"]  # 2 models x 12 rows beats 3 models x 3 rows
    assert len(shared) == 12


def test_page_states_only_what_the_reports_contain():
    rows = [_row("Read charts", a=_stats(9, 10), b=_stats(3, 10)) for _ in range(3)]
    rows += [_row("Spatial reasoning", a=_stats(8, 10), b=_stats(2, 10)) for _ in range(3)]
    cross = _report(rows, {"a": _stats(51, 60), "b": _stats(15, 60)})

    page = judge_summary.render(None, cross, None)

    assert "85% to 25%" in page
    assert "would score 12/24 (50%)" in page  # six rows x majority count 2, out of six rows x 4 tasks
    assert "spatial reasoning was the hardest skill (50%)" in page  # (24 + 6) / 60 pooled over both models
    assert "read charts the easiest (60%)" in page
    assert "<script" not in page
    assert "difficulty sweep" not in page.lower()  # no sweep data, so no sweep claim


def test_page_without_any_results_still_explains_the_method():
    page = judge_summary.render(None, None, None)

    assert "Three things to try" in page
    assert "Headline results" not in page
