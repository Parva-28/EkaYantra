from base64 import b64decode
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

from fastapi.testclient import TestClient
import httpx
from PIL import Image, ImageColor
import pytest

from backend.comparison import CONTROLLED_MODE, CONTROLLED_VARIANTS, generate_controlled_benchmark, run_metrics
from backend.evaluation import OpenRouter
from backend.families.networks import INACTIVE, MARKED_FAILURE, PROOF
from backend.judge_package import verify_package
from backend.main import create_app
from backend.tests.mock_app import MockVisionProvider


CONFIG = {
    "name": "Controlled Network Benchmark",
    "family": "network-diagrams",
    "questionType": "reachability",
    "difficulty": "medium",
    "mode": CONTROLLED_MODE,
    "taskCount": 4,
    "seed": "controlled-demo-v1",
}


def test_topology_and_failed_link_positions_vary_by_seed():
    for difficulty in ("easy", "medium", "hard"):
        a = generate_controlled_benchmark("controlled-demo-v1", difficulty, 8)
        b = generate_controlled_benchmark("other-seed", difficulty, 8)
        assert a == generate_controlled_benchmark("controlled-demo-v1", difficulty, 8)
        assert a[::4] != b[::4]
        assert len({(meta["variant"], meta["changedLinkId"]) for _, meta in a if "changedLinkId" in meta}) > 3


def test_frozen_set_renders_evaluates_and_exports(tmp_path, monkeypatch):
    models = ("test/failure-heuristic:free", "test/always-yes:free")
    monkeypatch.setenv("OPENROUTER_API_KEY", "local-mock-controlled")
    monkeypatch.setenv("EKAYANTRA_VISION_MODELS", ",".join(models))
    monkeypatch.setenv("EKAYANTRA_FREE_ONLY", "1")
    captured = {model: [] for model in models}
    original_predict = OpenRouter.predict
    mock = MockVisionProvider()

    def transport(request):
        body = json.loads(request.content)
        assert body["store"] is False and len(body["input"]) == 1
        assert body["provider"]["max_price"] == {"prompt": 0, "completion": 0, "image": 0, "request": 0}
        question, image = body["input"][0]["content"]
        assert question["type"] == "input_text" and image["type"] == "input_image"
        png = b64decode(image["image_url"].split(",", 1)[1])
        index = models.index(body["model"])
        captured[models[index]].append((question["text"], sha256(png).hexdigest()))
        answer = mock.predict(None, mock.controlled_models[index], question["text"], png)["prediction"]
        return httpx.Response(200, json={
            "status": "completed", "model": f"mock-returned-{index}",
            "output_text": answer + ", based on the diagram.", "usage": {"cost": 0},
        })

    def predict(provider, _, *args):
        with httpx.Client(transport=httpx.MockTransport(transport)) as client:
            return original_predict(provider, client, *args)

    monkeypatch.setattr(OpenRouter, "predict", predict)
    with TestClient(create_app(tmp_path)) as client:
        def generate(key):
            response = client.post("/api/experiments/generate", json=CONFIG, headers={"Idempotency-Key": key})
            assert response.status_code == 200, response.text
            path = "/api/experiments/" + response.json()["id"]
            return path, client.get(path).json()

        path, detail = generate("controlled-first")
        _, repeat = generate("controlled-repeat")
        record, tasks = detail["experiment"], detail["tasks"]
        assert record["id"] != repeat["experiment"]["id"]
        assert record["inputFingerprint"] == repeat["experiment"]["inputFingerprint"]
        assert len(tasks) == 16 and len({t["imageSha256"] for t in tasks}) == 16
        assert [t["imageSha256"] for t in tasks] == [t["imageSha256"] for t in repeat["tasks"]]
        for offset in range(0, 16, 4):
            group = tasks[offset:offset + 4]
            assert tuple(t["comparison"]["variant"] for t in group) == CONTROLLED_VARIANTS
            assert len({t["question"] for t in group}) == 1
            assert [t["referenceAnswer"] for t in group] == ["Yes", "Yes", "No", "Yes"]
            assert all(t["answerVerification"]["agreed"] and t["layoutValidation"]["passed"] for t in group)
            original, rearranged, essential, backup = [task["diagram"] for task in group]
            assert original["edges"] == rearranged["edges"] and original["nodes"] != rearranged["nodes"]
            assert all(link["status"] == "active" for link in original["edges"])
            for task, diagram in zip(group[2:], (essential, backup), strict=True):
                assert diagram["nodes"] == original["nodes"]
                changed = task["comparison"]["changedLinkId"]
                assert diagram["edges"] == [
                    dict(link, status="failed") if link["id"] == changed else link for link in original["edges"]
                ]
                with Image.open(BytesIO(client.get(task["questionImage"]).content)) as clean:
                    colors = set(clean.getdata())
                    assert ImageColor.getrgb(INACTIVE) in colors and ImageColor.getrgb(PROOF) not in colors
                    assert ImageColor.getrgb(MARKED_FAILURE) not in colors
                with Image.open(BytesIO(client.get(task["explanationImage"]).content)) as proof:
                    colors = set(proof.getdata())
                    assert {ImageColor.getrgb(MARKED_FAILURE), ImageColor.getrgb(PROOF)} <= colors
            assert group[2]["comparison"]["changedLinkId"] != group[3]["comparison"]["changedLinkId"]
            assert not group[2]["answerVerification"]["networkx"]["path"]
            assert group[3]["answerVerification"]["networkx"]["path"]

        with ZipFile(BytesIO(client.get(path + "/benchmark").content)) as bundle:
            for row, task in zip(map(json.loads, bundle.read("tasks.jsonl").splitlines()), tasks, strict=True):
                assert set(row) == {"taskId", "image", "imageSha256", "question"}
                assert row["question"] == task["question"]
                assert sha256(bundle.read(row["image"])).hexdigest() == task["imageSha256"]
        for model in models:
            response = client.post(path + "/evaluations", json={"model": model}, headers={"Idempotency-Key": model})
            assert response.status_code == 202, response.text
        assert captured[models[0]] == captured[models[1]] == [(t["question"], t["imageSha256"]) for t in tasks]
        report = client.get(path + "/export").json()
        runs = {run["model"]: run for run in report["evaluations"]}
        for index, model in enumerate(models):
            run = runs[model]
            assert run["inputFingerprint"] == record["inputFingerprint"]
            assert all(row["providerModel"] == f"mock-returned-{index}" for row in run["results"])
            assert all(row["rawResponse"] and row["usage"]["cost"] == 0 for row in run["results"])
            failure = run["metrics"]["failedLinks"]
            assert failure["all"] == {"eligible": 8, "attempted": 8, "graded": 8, "correct": 4}
            assert failure["essential"]["correct"] == (4 if index == 0 else 0)
            assert failure["backup"]["correct"] == (0 if index == 0 else 4)
            pairs = run["metrics"]["pairs"]
            assert pairs["layout"] == {"eligible": 4, "scored": 4, "passed": 4}
            assert pairs["criticalFailure"]["passed"] == (4 if index == 0 else 0)
            assert pairs["backupRoute"]["passed"] == (0 if index == 0 else 4)
        missing = run_metrics(tasks, [runs[models[0]]["results"][0]])["pairs"]
        assert all(pair == {"eligible": 4, "scored": 0, "passed": 0} for pair in missing.values())
    with TestClient(create_app(tmp_path)) as reopened:
        assert reopened.get(path + "/export").json() == report


def test_judge_export_regrades_saved_answers_and_detects_changes(tmp_path):
    provider = MockVisionProvider()
    with TestClient(create_app(tmp_path / "data", evaluation_provider=provider)) as client:
        response = client.post("/api/experiments/generate", json=dict(CONFIG, taskCount=1),
                               headers={"Idempotency-Key": "judge-experiment"})
        assert response.status_code == 200
        path = "/api/experiments/" + response.json()["id"]
        for model in provider.controlled_models:
            result = client.post(path + "/evaluations", json={"model": model}, headers={"Idempotency-Key": model})
            assert result.status_code == 202
        response = client.get(path + "/judge-package")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/zip"
        website = client.get(path + "/evaluations").json()
        saved = BytesIO(response.content)

    count, totals = verify_package(saved)
    assert count == 4 and len(totals) == 2
    for run, total in zip(website, totals, strict=True):
        assert total["accuracy"] == run["metrics"]["accuracy"]
        assert total["pairs"] == run["metrics"]["pairs"]
        assert total["matchedFailures"] == {"eligible": 1, "scored": 1, "passed": 0}

    with ZipFile(saved) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    assert b"Test data" in files["findings.md"] and b"backup-failure" in files["findings.md"]
    assert b"Reveal proof" in files["review.html"]
    image_name = next(name for name in files if name.startswith("images/"))
    report = json.loads(files["results.json"])
    invalid_key = json.loads(files["results.json"])
    task = invalid_key["tasks"][0]
    task["referenceAnswer"] = "No"
    task["answerVerification"]["networkx"]["reachable"] = False
    task["answerVerification"]["bfs"]["reachable"] = False
    report["evaluations"][0]["results"][0]["rawResponse"] = "No"
    for entry, replacement, error in (
        (image_name, files[image_name] + b"changed", "Clean image SHA-256 mismatch"),
        ("results.json", json.dumps(report), "Grade mismatch"),
        ("results.json", json.dumps(invalid_key), "Answer key disagrees with graph recomputation"),
    ):
        changed = BytesIO()
        with ZipFile(changed, "w") as archive:
            for name, body in files.items():
                archive.writestr(name, replacement if name == entry else body)
        with pytest.raises(ValueError, match=error):
            verify_package(changed)


def test_local_controlled_prompt_and_image_match_frozen_protocol(tmp_path, monkeypatch):
    from backend.evaluation import LocalVision

    requests = []
    def predict(self, client, model, prompt, png):
        requests.append((prompt, sha256(png).hexdigest()))
        return {"prediction": "No", "rawResponse": "No", "providerModel": model,
                "providerStatus": "completed", "finishReason": "stop", "usage": {}}

    monkeypatch.setenv("EKAYANTRA_LOCAL_VISION", "1")
    monkeypatch.setattr(LocalVision, "active_models", classmethod(lambda cls: {cls.model: "http://127.0.0.1:8340/v1"}))
    monkeypatch.setattr(LocalVision, "predict", predict)
    with TestClient(create_app(tmp_path)) as client:
        exp = client.post("/api/experiments/generate", json=dict(CONFIG, taskCount=1),
                          headers={"Idempotency-Key": "local-controlled-test"}).json()
        path = "/api/experiments/" + exp["id"]
        tasks = client.get(path).json()["tasks"]
        started = client.post(path + "/evaluations", json={"model": LocalVision.model},
                              headers={"Idempotency-Key": "local-one-word-test"})
        assert started.status_code == 202
        run = client.get(path + "/evaluations").json()[0]
        assert run["requestSettings"]["responseInstruction"] == LocalVision.binary_instruction
        assert requests == [(t["question"] + "\n\nAnswer with one word, Yes or No.", t["imageSha256"]) for t in tasks]
