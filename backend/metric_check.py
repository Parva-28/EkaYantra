"""Would looser benchmark-style grading change the saved grades?

    python -m backend.metric_check

Compares EkaYantra's strict grading with two ideas used by public benchmarks: ChartQA's 5% tolerance for numeric
answers, and a simplified form of the VQA answer cleanup. Reads saved replies only and sends no model requests.
The cleanup here is an approximation, not the official VQA evaluator.
"""
from .evaluation import NUMERIC_TYPES, normalize_answer, score_answer
from .snapshot import ROOT, shareable_ids
from .storage import Store

TOLERANCE = 0.05
NUMBER_WORDS = {word: str(number) for number, word in
                enumerate("zero one two three four five six seven eight nine ten".split())}


def _cleaned(reply):
    words = [w for w in reply.casefold().replace(",", "").strip().rstrip(".%").split() if w not in ("a", "an", "the")]
    return " ".join(NUMBER_WORDS.get(word, word) for word in words)


def _within_tolerance(task, result):
    kind = task["questionType"]
    try:
        expected = float(normalize_answer(kind, task["referenceAnswer"], reference=True))
        answer = float(str(result.get("parsedAnswer") or result.get("rawResponse") or "").strip().rstrip(".%"))
    except (TypeError, ValueError):
        return False
    return abs(answer - expected) <= TOLERANCE * abs(expected)


def compare_metrics(pairs):
    """pairs is a list of (task, saved result)."""
    wrong = [(t, r) for t, r in pairs if r["status"] == "incorrect" and t["questionType"] in NUMERIC_TYPES]
    unscorable = [(t, r) for t, r in pairs if r["status"] == "unscorable" and isinstance(r.get("rawResponse"), str)]
    return {
        "wrongNumeric": len(wrong),
        "withinTolerance": sum(_within_tolerance(t, r) for t, r in wrong),
        "unscorable": len(unscorable),
        "rescuedByCleanup": sum(score_answer(t, _cleaned(r["rawResponse"]))[0] == "correct" for t, r in unscorable),
    }


def saved_replies(store):
    for eid in shareable_ids(store):
        tasks = {task["id"]: task for task in store.tasks(eid)}
        for run in store.evaluations(eid):
            if run["model"].startswith(("mock/", "test/")):
                continue
            for result in run["results"]:
                if result["taskId"] in tasks:
                    yield tasks[result["taskId"]], result


def main():
    counts = compare_metrics(list(saved_replies(Store(ROOT / "data"))))
    print(f"Wrong numeric replies: {counts['wrongNumeric']}. "
          f"A {TOLERANCE:.0%} tolerance would accept {counts['withinTolerance']}.")
    print(f"Unscorable replies: {counts['unscorable']}. "
          f"Simplified VQA-style cleanup would grade {counts['rescuedByCleanup']} as correct.")


if __name__ == "__main__":
    main()
