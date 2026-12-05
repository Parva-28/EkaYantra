"""Acceptance for linked network tasks, clean exports, and pair scoring."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image

from backend.comparison import COMPARISON_VERSION, generate_comparison, run_metrics
from backend.families.networks import INACTIVE, MARKED_FAILURE, PROOF
from backend.main import create_app
from backend.tests.mock_app import MockVisionProvider

CONFIG = {
    "name": "Frozen Network Comparison",
    "family": "network-diagrams",
    "questionType": "reachability",
    "difficulty": "medium",
    "mode": "network-comparison",
    "taskCount": 4,
    "seed": "innodata-demo-v1",
}


def test_seeded_network_comparison_has_both_types_at_each_difficulty():
    for difficulty in ("easy", "medium", "hard"):
        variants = generate_comparison(CONFIG["seed"], difficulty, 8)
        assert variants == generate_comparison(CONFIG["seed"], difficulty, 8)
        failures = Counter(meta["failureType"] for _, meta in variants if meta["variant"] == "link-failure")
        assert failures == {"critical": 4, "backup": 4}


def test_comparison_normal_flow_reproducibility_rendering_and_exports(tmp_path):
    provider = MockVisionProvider()
    captured = {model: [] for model in provider.models}
    predict = provider.predict

    def capture(client, model, prompt, png):
        captured[model].append((prompt, sha256(png).hexdigest()))
        return predict(client, model, prompt, png)

    provider.predict = capture
    with TestClient(create_app(tmp_path, evaluation_provider=provider)) as client:
        start = client.post("/api/experiments/generate", json=CONFIG, headers={"Idempotency-Key": "comparison-1"})
        assert start.status_code == 200, start.text
        record = start.json()
        path = f"/api/experiments/{record['id']}"
        assert record["taskCount"] == record["requestedTaskCount"] == 12
        assert record["comparisonSetCount"] == 4
        assert record["generatorVersion"] == COMPARISON_VERSION
        tasks = client.get(path).json()["tasks"]
        replay = client.post("/api/experiments/generate", json=CONFIG, headers={"Idempotency-Key": "comparison-2"}).json()
        repeated = client.get(f"/api/experiments/{replay['id']}").json()["tasks"]
        for key in ("diagram", "comparison", "question", "answerVerification", "imageSha256"):
            assert [task[key] for task in tasks] == [task[key] for task in repeated]
        assert len({task["question"] for task in tasks}) == 1

        for index in range(4):
            original, rearranged, failed = tasks[index * 3:index * 3 + 3]
            assert [task["comparison"]["variant"] for task in (original, rearranged, failed)] == [
                "original", "rearranged", "link-failure",
            ]
            assert [task["answer"] for task in (original, rearranged, failed)] == [True, True, index % 2 == 1]
            assert all(task["answerVerification"]["agreed"] for task in (original, rearranged, failed))
            before, rotated, after = [task["diagram"] for task in (original, rearranged, failed)]
            assert before["edges"] == rotated["edges"]
            assert before["nodes"] == after["nodes"] and before["nodes"] != rotated["nodes"]
            assert [
                (n["id"], n["label"], n["role"]) for n in before["nodes"]
            ] == [(n["id"], n["label"], n["role"]) for n in rotated["nodes"]]
            (changed_before, changed_after), = [
                (a, b) for a, b in zip(before["edges"], after["edges"], strict=True) if a != b
            ]
            assert changed_before["status"] == "active"
            assert changed_after == dict(changed_before, status="failed")
            assert changed_after["id"] == failed["comparison"]["changedLinkId"]
            clean = client.get(failed["questionImage"]).content
            proof = client.get(failed["explanationImage"]).content
            with Image.open(BytesIO(clean)) as image:
                colors = set(image.getdata())
                assert not image.info
                assert tuple(bytes.fromhex(INACTIVE[1:])) in colors
                assert tuple(bytes.fromhex(MARKED_FAILURE[1:])) not in colors
                assert tuple(bytes.fromhex(PROOF[1:])) not in colors
            with Image.open(BytesIO(proof)) as image:
                colors = set(image.getdata())
                assert tuple(bytes.fromhex(MARKED_FAILURE[1:])) in colors
                assert tuple(bytes.fromhex(PROOF[1:])) in colors

        with ZipFile(BytesIO(client.get(f"{path}/benchmark").content)) as bundle:
            rows = [json.loads(line) for line in bundle.read("tasks.jsonl").splitlines()]
            assert len(rows) == 12
            for row, task in zip(rows, tasks, strict=True):
                assert set(row) == {"taskId", "question", "instructions", "answerFormat", "image", "imageSha256"}
                assert sha256(bundle.read(row["image"])).hexdigest() == task["imageSha256"]

        for model in provider.models:
            start_run = client.post(f"{path}/evaluations", json={"model": model}, headers={"Idempotency-Key": model})
            assert start_run.status_code == 202, start_run.text
        for predictions in captured.values():
            expected = [(f"{task['question']}\n\n{task['assumptions']}\n\nReply with Yes or No only.", task["imageSha256"])
                        for task in tasks[:len(predictions)]]
            assert predictions == expected
        assert captured[provider.models[0]][:9] == captured[provider.models[1]]

        exported = client.get(f"{path}/export").json()
        runs = {run["model"]: run for run in exported["evaluations"]}
        a, b = [runs[model] for model in provider.models]
        assert a["provider"] == b["provider"] == "Mock provider"
        assert a["metrics"]["accuracy"] == {
            "eligible": 12, "graded": 11, "correct": 7, "incorrect": 4, "unscorable": 1, "failed": 0,
            "missing": 0, "reportedCost": None, "costReportedFor": 0,
        }
        assert a["metrics"]["pairs"] == {
            "layout": {"eligible": 4, "scored": 4, "passed": 2},
            "criticalFailure": {"eligible": 2, "scored": 2, "passed": 1},
            "backupRoute": {"eligible": 2, "scored": 1, "passed": 0},
        }
        assert b["metrics"]["accuracy"]["failed"] == 1
        assert b["metrics"]["accuracy"]["missing"] == 3
        assert a["results"][0]["rawResponse"] == " Yes "
        assert a["results"][-1]["matchedMisconceptions"] == ["Assuming the failed link blocks every route"]
        assert run_metrics(tasks, [])["accuracy"]["missing"] == 12

    with TestClient(create_app(tmp_path)) as reopened:
        assert reopened.get(f"{path}/export").json() == exported


def test_comparison_requires_reachability_and_valid_set_count(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        for change in ({"questionType": "failover-route"}, {"taskCount": 9}, {"family": "geometry-grids", "questionType": "grid-path"}):
            result = client.post("/api/experiments/generate", json={**CONFIG, **change},
                                 headers={"Idempotency-Key": "invalid-comparison"})
            assert result.status_code == 422


def test_stopped_run_resumes_only_unattempted_tasks(tmp_path):
    from backend.evaluation import run_evaluation

    provider = MockVisionProvider()
    app = create_app(tmp_path, evaluation_provider=provider)
    with TestClient(app) as client:
        record = client.post("/api/experiments/generate", json=CONFIG,
                             headers={"Idempotency-Key": "resume-comparison"}).json()
        path = f"/api/experiments/{record['id']}/evaluations"
        model = provider.models[1]
        client.post(path, json={"model": model}, headers={"Idempotency-Key": "resume-model"})
        before, = client.get(path).json()
        assert before["status"] == "partial"
        assert len(before["results"]) == 9
        queued = app.state.store.requeue_unattempted(before["id"])
        run_evaluation(app.state.store, provider, queued)
        after, = client.get(path).json()
        assert after["results"][:9] == before["results"]
        assert len({result["taskId"] for result in after["results"]}) == 12
        assert after["metrics"]["accuracy"]["failed"] == 1
        assert after["metrics"]["accuracy"]["missing"] == 0
        assert app.state.store.requeue_unattempted(after["id"]) is None

