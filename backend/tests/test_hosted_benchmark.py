import json

import pytest

from backend.evaluation import new_evaluation
from backend.hosted_benchmark import requeue_interrupted
from backend.storage import Store


@pytest.mark.parametrize("tracking, possibly_sent", [(False, True), (True, True), (True, False)])
def test_resume_preserves_completed_replies_and_skips_unknown_requests(tmp_path, tracking, possibly_sent):
    store = Store(tmp_path)
    experiment = {"id": "test", "taskCount": 3}
    tasks = [
        dict(id=str(i), question="Can A reach B?", referenceAnswer="Yes", imageSha256=f"hash-{i}")
        for i in range(3)
    ]
    settings = {"responseInstruction": "Answer Yes or No."}
    run = new_evaluation(experiment, "qwen/qwen3.8-27b", "Groq", settings)
    first = {"taskId": "0", "status": "correct", "rawResponse": "Yes"}
    run["results"].append(first)
    run["summary"]["correct"] = 1
    if tracking:
        run["trackInFlight"] = True
        if possibly_sent:
            run["inFlight"] = dict(taskId="1", imageSha256="hash-1", modelInputPrompt="Can A reach B?")
    with store.connect() as db:
        db.execute("INSERT INTO experiments VALUES(?,?,?,?)", ("test","test","test",json.dumps(experiment)))
        db.execute("INSERT INTO evaluation_runs VALUES(?,?,?,'running',0,?)",
                   (run["id"],"test","test",json.dumps(run)))
    resumed = requeue_interrupted(store, run["id"], tasks)
    assert resumed["results"][0] == first
    assert resumed["summary"]["error"] == int(possibly_sent)
    if possibly_sent:
        assert resumed["results"][1]["taskId"] == "1"
        assert "unknown" in resumed["results"][1]["error"]
    assert "inFlight" not in resumed
    assert requeue_interrupted(store, run["id"], tasks) is None
