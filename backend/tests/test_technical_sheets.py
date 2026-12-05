from collections import Counter

from fastapi.testclient import TestClient
from PIL import Image, ImageColor
import pytest

from backend.evaluation import new_evaluation, run_evaluation, score_answer
from backend.families import technical_sheets as sheets
from backend.main import create_app

FAMILIES = list(sheets.CATALOG)
LEVELS = ("easy", "medium", "hard")


def expected_answer(spec):
    """Solve each sheet from what is drawn, without using the generator's target or its checker."""
    family = spec["family"]
    if family == "house-blueprints":
        return spec["labels"][spec["widths"].index(max(spec["widths"]))]
    if family == "vehicle-blueprints":
        # The three dimension lines are front overhang, wheelbase and overall length, in that order.
        return spec["labels"][1]
    if family == "circuit-schematics":
        return next(path["ref"] for path in spec["paths"] if path["pin"] == int(spec["question"].split("pin ")[1].split()[0]))
    if family == "cad-drawings":
        asked = int(spec["question"].split("diameter of ")[1].split()[0])
        return spec["labels"][spec["diameters"].index(asked)]
    return max(spec["rows"], key=lambda row: row["minimum"] - row["available"])["sku"]


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as running:
        yield running


def _generate(client, family, level, seed, key):
    config = {"name": "Sheets", "family": family, "questionType": sheets.CATALOG[family][1],
              "difficulty": level, "taskCount": 4, "seed": seed}
    response = client.post("/api/experiments/generate", json=config, headers={"Idempotency-Key": "technical-sheet-" + key})
    assert response.status_code == 200, response.text
    record = response.json()
    return record, client.app.state.store.tasks(record["id"])


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("level", LEVELS)
def test_each_sheet_family_is_verified_and_repeats_from_its_seed(client, family, level):
    record, first = _generate(client, family, level, "repeat", "first")
    _, again = _generate(client, family, level, "repeat", "again")
    _, other = _generate(client, family, level, "another-seed", "other")

    assert record["verificationStatus"] == "verified" and len(first) == 4
    assert all(task["answerVerification"]["agreed"] for task in first)
    assert [t["imageSha256"] for t in first] == [t["imageSha256"] for t in again]
    assert [t["imageSha256"] for t in first] != [t["imageSha256"] for t in other]
    assert len({t["imageSha256"] for t in first}) == 4


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("level", LEVELS)
def test_reference_answers_match_a_separate_solution(family, level):
    for seed in range(25):
        for spec in sheets.generate(family, f"solve-{seed}", level, sheets.CATALOG[family][1], 4):
            assert spec["target"] == expected_answer(spec)


@pytest.mark.parametrize("family", FAMILIES)
def test_no_single_repeated_answer_does_well(family):
    answers = Counter(spec["target"] for seed in range(100)
                      for spec in sheets.generate(family, f"balance-{seed}", "medium", sheets.CATALOG[family][1], 4))
    assert answers.most_common(1)[0][1] / sum(answers.values()) < 0.45


@pytest.mark.parametrize("family", FAMILIES)
def test_the_checker_rejects_a_wrong_target(family):
    spec = sheets.generate(family, "tamper", "medium", sheets.CATALOG[family][1], 1)[0]
    choices = spec.get("labels") or [path["ref"] for path in spec.get("paths", [])] or [row["sku"] for row in spec["rows"]]
    spec["target"] = next(choice for choice in choices if choice != spec["target"])
    with pytest.raises(ValueError):
        sheets.verify(spec, b"{}")


@pytest.mark.parametrize("family", FAMILIES)
def test_the_proof_marks_stay_out_of_the_model_input(client, family):
    _, tasks = _generate(client, family, "medium", "proof", "proof")
    store = client.app.state.store
    proof_color = ImageColor.getrgb(sheets.PROOF)
    for task in tasks:
        with Image.open(store.images / f"{task['id']}.png") as clean:
            assert proof_color not in set(clean.convert("RGB").getdata())
        with Image.open(store.images / f"{task['id']}.explanation.png") as proof:
            assert proof_color in set(proof.convert("RGB").getdata())


@pytest.mark.parametrize("family", FAMILIES)
def test_a_model_receives_only_the_clean_sheet_and_question(client, family):
    record, tasks = _generate(client, family, "medium", "isolation", "isolation")
    store = client.app.state.store
    sent = []

    class Recorder:
        def predict(self, http, model, prompt, png):
            task = tasks[len(sent)]
            sent.append((prompt, png))
            return dict(prediction=task["referenceAnswer"].lower() + ".", rawResponse=task["referenceAnswer"].lower() + ".",
                        providerModel=model, providerResponseId="r", providerStatus="completed",
                        finishReason="stop", usage={})

    run = new_evaluation(store.experiment(record["id"]), "test/recorder", "Test", {})
    saved, _ = store.enqueue_evaluation(run, "sheet-isolation")
    run_evaluation(store, Recorder(), saved)

    for task, (prompt, png) in zip(tasks, sent, strict=True):
        assert png == (store.images / f"{task['id']}.png").read_bytes()
        assert prompt.startswith(task["question"]) and task["assumptions"] in prompt
        assert task["explanation"] not in prompt
    assert store.evaluations(record["id"])[0]["summary"]["correct"] == 4


def test_a_sentence_is_unscorable_rather_than_marked_wrong():
    task = {"family": "inventory-reports", "questionType": "inventory-shortage", "referenceAnswer": "WH-883",
            "question": "Which SKU needs the most units?", "diagram": {}}
    assert score_answer(task, "wh-883")[0] == "correct"
    assert score_answer(task, "The item that needs the most units is WH-883")[0] == "unscorable"
    assert score_answer(task, "WH-101")[0] == "incorrect"


def test_samples_from_an_older_sheet_version_stay_out_of_the_shared_copy(client):
    import json
    from backend.snapshot import shareable_ids
    current, _ = _generate(client, "circuit-schematics", "medium", "share-new", "share-new")
    older, _ = _generate(client, "cad-drawings", "medium", "share-old", "share-old")
    store = client.app.state.store
    with store.connect() as db:
        db.execute("UPDATE experiments SET record=? WHERE id=?",
                   (json.dumps(dict(store.experiment(older["id"]), generatorVersion="technical-sheets-v1")), older["id"]))

    assert shareable_ids(store) == [current["id"]]
