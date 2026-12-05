from backend.comparison import run_metrics
from backend.metric_check import compare_metrics


def _tasks(sets=4):
    return [{"id": f"{index}-{variant}", "comparison": {"setIndex": index, "variant": variant}, "referenceAnswer": answer}
            for index in range(sets)
            for variant, answer in (("original", "Yes"), ("rearranged", "Yes"),
                                    ("essential-failure", "No"), ("backup-failure", "Yes"))]


def _results(tasks, answer):
    return [{"taskId": t["id"], "status": "correct" if answer(t) == t["referenceAnswer"] else "incorrect"} for t in tasks]


def test_always_answering_yes_gets_half_the_failed_link_diagrams_and_no_pair():
    tasks = _tasks()

    pair = run_metrics(tasks, _results(tasks, lambda task: "Yes"))["failurePair"]

    assert pair == {"eligible": 4, "scored": 4, "passed": 0, "singleCorrect": 4}


def test_a_pair_counts_only_when_both_failed_link_versions_are_graded():
    tasks = _tasks(2)
    results = _results(tasks, lambda task: task["referenceAnswer"])
    next(r for r in results if r["taskId"] == "1-backup-failure")["status"] = "unscorable"

    pair = run_metrics(tasks, results)["failurePair"]

    assert pair == {"eligible": 2, "scored": 1, "passed": 1, "singleCorrect": 2}


def test_benchmarks_without_both_failure_versions_report_no_paired_score():
    tasks = [{"id": v, "comparison": {"setIndex": 0, "variant": v, "failureType": "critical"}}
             for v in ("original", "rearranged", "link-failure")]

    assert "failurePair" not in run_metrics(tasks, [])


def test_metric_check_counts_what_looser_grading_would_change():
    number = {"questionType": "counting", "referenceAnswer": "100", "family": "object-scenes", "diagram": {}, "question": "How many?"}
    word = {"questionType": "counting", "referenceAnswer": "2", "family": "object-scenes", "diagram": {}, "question": "How many?"}
    pairs = [
        (number, {"status": "incorrect", "rawResponse": "104"}),   # within 5 percent
        (number, {"status": "incorrect", "rawResponse": "120"}),   # outside it
        (word, {"status": "unscorable", "rawResponse": "Two."}),   # number word
        (word, {"status": "unscorable", "rawResponse": "I cannot tell"}),
        (word, {"status": "correct", "rawResponse": "2"}),
    ]

    assert compare_metrics(pairs) == {"wrongNumeric": 2, "withinTolerance": 1, "unscorable": 2, "rescuedByCleanup": 1}


def test_the_two_minute_summary_reports_each_models_most_complete_pair_run():
    from backend.judge_summary import paired_findings

    def run(model, passed, scored):
        return {"model": model, "metrics": {"failurePair": {"eligible": 4, "scored": scored, "passed": passed, "singleCorrect": 0}}}

    evidence = {"hosted": "h", "holdout": "o", "experiments": [
        {"id": "h", "runs": [run("vendor/steady", 4, 4), run("vendor/shaky:free", 0, 4), run("vendor/shaky:free", 2, 2)]},
        {"id": "o", "runs": [run("vendor/unscored", 0, 0)]},
    ]}

    lines = paired_findings(evidence)

    assert len(lines) == 1
    assert "steady 4/4, shaky 0/4" in lines[0] and "unscored" not in lines[0]
    assert paired_findings({}) == [] and paired_findings(None) == []
