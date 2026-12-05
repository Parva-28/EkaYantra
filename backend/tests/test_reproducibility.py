import json

from fastapi.testclient import TestClient
import pytest

from backend import reproducibility
from backend.main import create_app

CONTROLLED = {"name": "Repro test", "family": "network-diagrams", "questionType": "reachability", "difficulty": "medium",
              "taskCount": 1, "seed": "repro-test", "mode": "controlled-network-benchmark"}


@pytest.fixture
def benchmark(tmp_path):
    app = create_app(tmp_path)
    client = TestClient(app)
    created = client.post("/api/experiments/generate", headers={"Idempotency-Key": "repro-generate"}, json=CONTROLLED)
    assert created.status_code == 200, created.text
    return client, app.state.store, created.json()["id"]


def _check(client, eid):
    response = client.post(f"/api/experiments/{eid}/reproducibility")
    assert response.status_code == 200, response.text
    return response.json()["latest"]


def test_frozen_benchmark_regenerates_identically_and_the_result_is_saved(benchmark):
    client, _, eid = benchmark
    assert client.get(f"/api/experiments/{eid}/reproducibility").json() == {"latest": None, "history": []}

    record = _check(client, eid)

    assert record["status"] == "verified"
    assert record["counts"]["imagesMatched"] == record["counts"]["tasksMatched"] == 4
    assert [row["variant"] for row in record["tasks"]] == ["original", "rearranged", "essential-failure", "backup-failure"]
    assert all(row["proofMatched"] for row in record["tasks"])
    assert record["configuration"]["seed"] == "repro-test" and record["fingerprintMatched"]
    assert client.get(f"/api/experiments/{eid}/reproducibility").json()["latest"]["id"] == record["id"]


def _regenerate_with(monkeypatch, change):
    """Make the check's regeneration differ from the frozen files in a chosen way."""
    from PIL import Image
    original = reproducibility.generate_experiment

    def generate(store, config, key):
        record = original(store, config, key)
        for task in store.tasks(record["id"]):
            path = store.images / f"{task['id']}.png"
            with Image.open(path) as picture:
                change(picture.convert("RGB")).save(path, format="PNG", compress_level=0)
        return record

    monkeypatch.setattr(reproducibility, "generate_experiment", generate)


def test_identical_pixels_with_different_png_bytes_are_verified_and_labelled(benchmark, monkeypatch):
    client, _, eid = benchmark
    _regenerate_with(monkeypatch, lambda picture: picture)  # same pixels, different compression

    record = _check(client, eid)

    assert record["status"] == "verified"
    assert record["counts"]["imagesMatched"] == 0 and record["counts"]["pixelsMatched"] == 4
    assert all(row["result"] == "Pixels identical" and row["encodingOnly"] and not row["differences"] for row in record["tasks"])
    assert "compresses PNGs differently" in reproducibility.summary(record)


def test_a_single_changed_pixel_is_still_a_mismatch(benchmark, monkeypatch):
    client, _, eid = benchmark

    def nudge(picture):
        r, g, b = picture.getpixel((5, 5))
        picture.putpixel((5, 5), (r ^ 1, g, b))
        return picture

    _regenerate_with(monkeypatch, nudge)

    record = _check(client, eid)

    assert record["status"] == "mismatch" and record["counts"]["pixelsMatched"] == 0
    assert all(row["result"] == "Image changed" for row in record["tasks"])


def test_repeated_checks_keep_the_regenerated_images_and_agree(benchmark):
    client, store, eid = benchmark
    first, second = _check(client, eid), _check(client, eid)

    history = client.get(f"/api/experiments/{eid}/reproducibility").json()["history"]
    assert [item["id"] for item in history] == [second["id"], first["id"]]
    assert first["regeneratedInputFingerprint"] == second["regeneratedInputFingerprint"]

    task = store.tasks(eid)[0]
    image = client.get(f"/api/experiments/{eid}/reproducibility/{second['id']}/images/{task['id']}")
    assert image.status_code == 200 and image.content == (store.images / f"{task['id']}.png").read_bytes()
    for bad in (f"{second['id']}/images/..%2F..%2Fekayantra", f"{'0' * 32}/images/{task['id']}", f"{second['id']}/images/{'0' * 32}"):
        assert client.get(f"/api/experiments/{eid}/reproducibility/{bad}").status_code == 404


def test_an_altered_saved_png_is_named_without_being_overwritten(benchmark):
    client, store, eid = benchmark
    task = store.tasks(eid)[2]
    altered = b"not the frozen image"
    (store.images / f"{task['id']}.png").write_bytes(altered)

    record = _check(client, eid)

    assert record["status"] == "mismatch"
    row = next(r for r in record["tasks"] if r["taskId"] == task["id"])
    assert row["result"] == "Saved PNG altered" and row["variant"] == "essential-failure"
    assert row["regeneratedImageSha256"] == task["imageSha256"]  # the generator still reproduces the frozen image
    assert (store.images / f"{task['id']}.png").read_bytes() == altered  # the check never rewrites saved files
    assert sum(r["result"] == "Matched" for r in record["tasks"]) == 3


def test_a_changed_question_and_a_missing_task_are_reported_per_task(benchmark):
    client, store, eid = benchmark
    first, last = store.tasks(eid)[0], store.tasks(eid)[3]
    with store.connect() as db:
        db.execute("UPDATE tasks SET record=? WHERE id=?", (json.dumps(dict(first, question="Is Server B green?")), first["id"]))
        db.execute("DELETE FROM tasks WHERE id=?", (last["id"],))

    record = _check(client, eid)

    results = {(r["setIndex"], r["variant"]): r for r in record["tasks"]}
    changed = results[(0, "original")]
    assert changed["result"] == "Question changed"
    assert changed["differences"][0]["expected"] == "Is Server B green?"
    assert results[(0, "backup-failure")]["result"] == "Missing task in the saved benchmark"
    assert record["status"] == "mismatch"


def test_a_benchmark_without_frozen_fields_says_exactly_what_is_missing(benchmark):
    client, store, eid = benchmark
    experiment = store.experiment(eid)
    experiment.pop("inputFingerprint")
    with store.connect() as db:
        db.execute("UPDATE experiments SET record=? WHERE id=?", (json.dumps(experiment), eid))

    record = _check(client, eid)

    assert record["status"] == "incomplete"
    assert any("inputFingerprint" in item for item in record["missing"])
    assert client.get(f"/api/experiments/{eid}").status_code == 200  # still browsable


def test_model_requests_carry_only_the_clean_png_and_the_question(benchmark):
    from backend.evaluation import new_evaluation, run_evaluation
    _, store, eid = benchmark
    sent = []

    class Recorder:
        def predict(self, client, model, prompt, png):
            sent.append((prompt, png))
            return dict(prediction="Yes", rawResponse="Yes", providerModel=model, providerResponseId="r",
                        providerStatus="completed", finishReason="stop", usage={})

    experiment = store.experiment(eid)
    instruction = "Answer with one word, Yes or No."
    run = new_evaluation(experiment, "test/recorder", "Test", {"responseInstruction": instruction})
    run["inputFingerprint"] = experiment["inputFingerprint"]
    saved, _ = store.enqueue_evaluation(run, "isolation-check")
    run_evaluation(store, Recorder(), saved)

    tasks = store.tasks(eid)
    assert len(sent) == len(tasks)
    for task, (prompt, png) in zip(tasks, sent):
        assert png == (store.images / f"{task['id']}.png").read_bytes()
        assert png != (store.images / f"{task['id']}.explanation.png").read_bytes()
        assert prompt == f"{task['question']}\n\n{instruction}"
        assert task["explanation"] not in prompt and "Router" not in prompt and json.dumps(task["diagram"])[:40] not in prompt
    saved_results = store.evaluations(eid)[0]["results"]
    assert [r["imageSha256"] for r in saved_results] == [t["imageSha256"] for t in tasks]


def _package(store, eid):
    from backend.judge_package import make_judge_package
    report = dict(experiment=store.experiment(eid), tasks=store.tasks(eid), evaluations=store.evaluations(eid))
    return make_judge_package(store, report, include_submission=False)


def _rewrite(package, name, transform):
    from io import BytesIO
    from zipfile import ZipFile, ZIP_DEFLATED
    out = BytesIO()
    with ZipFile(BytesIO(package)) as src, ZipFile(out, "w", ZIP_DEFLATED) as dst:
        for item in src.namelist():
            data = src.read(item)
            dst.writestr(item, transform(data) if item == name else data)
    return out.getvalue()


def test_the_judge_package_carries_consistent_evidence_and_detects_tampering(benchmark):
    from io import BytesIO
    from zipfile import ZipFile
    from backend.judge_package import verify_package
    client, store, eid = benchmark
    _check(client, eid)
    package = _package(store, eid)

    with ZipFile(BytesIO(package)) as archive:
        names = set(archive.namelist())
        manifest = json.loads(archive.read("manifest.json"))
        repro = json.loads(archive.read("reproducibility.json"))
        walkthrough = archive.read("task.html").decode()
    assert {"manifest.json", "verification.json", "reproducibility.json", "task.html", "tasks.jsonl", "review.html"} <= names
    assert manifest["configuration"]["seed"] == "repro-test" and len(manifest["tasks"]) == 4
    assert repro["status"] == "verified"
    assert 'src="images/' in walkthrough and 'src="proofs/' in walkthrough and "file:" not in walkthrough
    assert verify_package(BytesIO(package))[0] == 4

    image = manifest["tasks"][1]["image"]
    for name, transform in ((image, lambda b: b + b"x"),
                            ("manifest.json", lambda b: b.replace(b'"referenceAnswer": "Yes"', b'"referenceAnswer": "No"', 1))):
        with pytest.raises(ValueError):
            verify_package(BytesIO(_rewrite(package, name, transform)))


def test_overlapping_checks_for_one_benchmark_are_refused(benchmark):
    client, _, eid = benchmark
    lock = reproducibility._locks.setdefault(eid, reproducibility.threading.Lock())
    lock.acquire()
    try:
        assert client.post(f"/api/experiments/{eid}/reproducibility").status_code == 409
    finally:
        lock.release()
