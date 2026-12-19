"""Understanding study: saved redraws, the text-only condition, scoring, and the pixel-only network check."""
from copy import deepcopy
from io import BytesIO
import json
import re

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from backend import teach, teach_card, trust_audit, understanding
from backend.evaluation import new_evaluation, run_evaluation
from backend.families.network_pixels import check_against_graph, read_network_png
from backend.families.networks import independent_bfs
from backend.main import create_app
from backend.service import generate_experiment
from backend.text_inputs import PREAMBLE, TEXT_ONLY, describe
from backend.views import REDRAW_MODE, redraw_entries


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as running:
        yield running


def _generate(client, family, kind, seed="understanding"):
    config = {"name": "Understanding", "family": family, "questionType": kind,
              "difficulty": "medium", "taskCount": 4, "seed": seed}
    response = client.post("/api/experiments/generate", json=config,
                           headers={"Idempotency-Key": f"u-{family}-{kind}-{seed}"})
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _redraw_experiment(store, source_id, family, kind):
    config = dict(mode=REDRAW_MODE, family=family, questionType=kind, difficulty="medium", taskCount=4,
                  seed="redraws", sourceExperimentId=source_id, name="Redraws")
    return generate_experiment(store, config, f"redraws-{source_id}")


def test_network_redraws_keep_or_change_the_verified_answer(client):
    store = client.app.state.store
    tasks = store.tasks(_generate(client, "network-diagrams", "reachability"))
    originals = {t["id"]: t for t in tasks}
    by_view = {}
    for spec, link in redraw_entries(tasks):
        by_view.setdefault(link["view"], []).append((spec, link))
    assert by_view.get("rearranged") and by_view.get("link")
    for spec, link in by_view["link"]:
        original = originals[link["originalTaskId"]]
        after = "Yes" if independent_bfs(spec)["reachable"] else "No"
        assert after != original["referenceAnswer"] and link["sameAnswer"] is False
        changed = [e for e, o in zip(spec["edges"], original["diagram"]["edges"]) if e != o]
        assert len(changed) == 1  # exactly one link switched
    for spec, link in by_view["rearranged"]:
        assert link["sameAnswer"] is True
        answer = "Yes" if independent_bfs(spec)["reachable"] else "No"
        assert answer == originals[link["originalTaskId"]]["referenceAnswer"]


def test_redraws_are_saved_as_verified_tasks_linked_to_their_originals(client, tmp_path, monkeypatch):
    store = client.app.state.store
    source = _generate(client, "bar-pie-charts", "bar-comparison")
    record = _redraw_experiment(store, source, "bar-pie-charts", "bar-comparison")
    saved = store.tasks(record["id"])
    originals = {t["id"]: t for t in store.tasks(source)}
    assert saved and all(t["redraw"]["originalTaskId"] in originals for t in saved)
    assert all(t["verificationStatus"] == "verified" and t["imageSha256"] for t in saved)
    horizontal = [t for t in saved if t["redraw"]["view"] == "horizontal"]
    assert horizontal and all("tallest" not in t["question"] for t in horizontal)
    swapped = [t for t in saved if t["redraw"]["view"] == "winner"]
    assert swapped and all(t["redraw"]["sameAnswer"] is False for t in swapped)
    for task in swapped:
        assert task["referenceAnswer"] != originals[task["redraw"]["originalTaskId"]]["referenceAnswer"]
    assert _redraw_experiment(store, source, "bar-pie-charts", "bar-comparison")["id"] == record["id"]
    # verify() re-solves each redraw, so a manifest answer that disagrees with the solvers is caught.
    rows = [dict(taskId=t["id"], imageSha256=t["imageSha256"], answer=t["referenceAnswer"],
                 **{k: t["redraw"][k] for k in ("originalTaskId", "view")}) for t in saved]
    entry = dict(family="bar-pie-charts", questionType="bar-comparison", sourceExperimentId=source,
                 redrawExperimentId=record["id"], redraws=rows)
    monkeypatch.setattr(understanding, "MANIFEST", tmp_path / "understanding.json")
    understanding.MANIFEST.write_text(json.dumps({"combinations": [entry]}), encoding="utf-8")
    assert understanding.verify(store)
    rows[0]["answer"] = "not the answer"
    understanding.MANIFEST.write_text(json.dumps({"combinations": [entry]}), encoding="utf-8")
    assert not understanding.verify(store)


def test_a_source_without_redraws_is_refused(client, monkeypatch):
    store = client.app.state.store
    source = _generate(client, "flood-maps", "flood-road")
    monkeypatch.setattr("backend.service.redraw_entries", lambda tasks: [])
    with pytest.raises(Exception, match="no verified redraws"):
        _redraw_experiment(store, source, "flood-maps", "flood-road")


class RecordingProvider:
    def __init__(self):
        self.seen = []

    def predict(self, client, model, prompt, png):
        self.seen.append((prompt, png))
        return {"prediction": "Below", "rawResponse": "Below", "providerModel": model,
                "providerStatus": "completed", "finishReason": "stop", "usage": {}}


def test_text_only_runs_send_the_data_and_no_image(client):
    store = client.app.state.store
    eid = _generate(client, "lab-reports", "lab-range")
    tasks = store.tasks(eid)
    text = describe(tasks[0])
    assert "Potassium" in text and str(tasks[0]["diagram"]["result"]) in text
    assert tasks[0]["referenceAnswer"] not in text
    provider = RecordingProvider()
    run = new_evaluation(store.experiment(eid), "mock/text", "Mock provider", {"inputMode": TEXT_ONLY})
    saved, _ = store.enqueue_evaluation(run, "text-only-test")
    run_evaluation(store, provider, saved)
    assert len(provider.seen) == len(tasks)
    assert all(png is None and prompt.startswith(PREAMBLE) for prompt, png in provider.seen)
    final = store.evaluations(eid)[0]
    assert all(r["imageSha256"] is None for r in final["results"])
    assert {r["status"] for r in final["results"]} <= {"correct", "incorrect"}


def test_coordinate_only_families_have_no_text_form(client):
    store = client.app.state.store
    assert describe(store.tasks(_generate(client, "flood-maps", "flood-road"))[0]) is None


def test_network_text_lists_links_without_the_answer(client):
    store = client.app.state.store
    task = store.tasks(_generate(client, "network-diagrams", "reachability"))[0]
    text = describe(task)
    assert "Computer A" in text and "Server B" in text
    assert not re.search(r"\b(Yes|No)\b", text)


def _result(task_id, status, answer):
    return {"taskId": task_id, "status": status, "parsedAnswer": answer, "prediction": answer}


def test_understanding_needs_the_original_and_every_redraw_right(monkeypatch):
    data = {"combinations": [{
        "family": "lab-reports", "questionType": "lab-range", "sourceExperimentId": "src", "redrawExperimentId": "red",
        "redraws": [
            {"taskId": "r1", "originalTaskId": "t1", "view": "rows", "label": "Rows swapped", "sameAnswer": True},
            {"taskId": "r2", "originalTaskId": "t1", "view": "result", "label": "New result", "sameAnswer": False},
            {"taskId": "r3", "originalTaskId": "t2", "view": "rows", "label": "Rows swapped", "sameAnswer": True},
            {"taskId": "r4", "originalTaskId": "t2", "view": "result", "label": "New result", "sameAnswer": False},
        ]}]}
    originals = {"t1": _result("t1", "correct", "below"), "t2": _result("t2", "correct", "within")}
    parts = {
        "redraws": {"r1": _result("r1", "correct", "below"), "r2": _result("r2", "correct", "within"),
                    "r3": _result("r3", "correct", "within"), "r4": _result("r4", "incorrect", "within")},
        "repeat": {"t1": _result("t1", "correct", "below"), "t2": _result("t2", "incorrect", "above")},
        "text": {"t1": _result("t1", "correct", "below"), "t2": _result("t2", "incorrect", "above")},
    }
    monkeypatch.setattr(understanding, "_original_results", lambda store, eid, model, kind: originals)
    monkeypatch.setattr(understanding, "_latest", lambda store, eid, model, part, kind: parts[part])
    score = understanding.score_model(None, "mock", data)
    assert score["tasks"] == 2
    assert (score["accuracy"]["n"], score["understanding"]["n"]) == (2, 1)
    assert (score["followedChange"]["n"], score["followedChange"]["of"]) == (1, 2)
    assert score["repeatedOldAnswer"]["n"] == 1  # t2's changed redraw got the old answer back
    assert (score["noiseFloor"]["n"], score["noiseFloor"]["of"]) == (1, 2)
    assert score["seeOrReason"]["both"] == 1 and score["seeOrReason"]["imageOnly"] == 1
    assert score["cells"]["lab-reports|New result"] == {"n": 2, "right": 1, "sameAnswer": False}


def test_a_missing_redraw_reply_leaves_the_task_unscored(monkeypatch):
    data = {"combinations": [{
        "family": "lab-reports", "questionType": "lab-range", "sourceExperimentId": "src", "redrawExperimentId": "red",
        "redraws": [{"taskId": "r1", "originalTaskId": "t1", "view": "rows", "label": "Rows swapped", "sameAnswer": True}]}]}
    monkeypatch.setattr(understanding, "_original_results", lambda *a: {"t1": _result("t1", "correct", "below")})
    monkeypatch.setattr(understanding, "_latest", lambda *a: {})
    score = understanding.score_model(None, "mock", data)
    assert score["tasks"] == 0 and score["accuracy"]["rate"] is None


def test_an_unscorable_repeat_is_not_counted_as_noise(monkeypatch):
    data = {"combinations": [{
        "family": "lab-reports", "questionType": "lab-range", "sourceExperimentId": "src", "redrawExperimentId": "red",
        "redraws": [{"taskId": "r1", "originalTaskId": "t1", "view": "rows", "label": "Rows swapped", "sameAnswer": True}]}]}
    monkeypatch.setattr(understanding, "_original_results", lambda *a: {"t1": _result("t1", "correct", "below")})
    parts = {"redraws": {}, "text": None, "repeat": {"t1": _result("t1", "unscorable", None)}}
    monkeypatch.setattr(understanding, "_latest", lambda store, eid, model, part, kind: parts[part])
    assert understanding.score_model(None, "mock", data)["noiseFloor"]["of"] == 0


def test_wilson_interval_brackets_the_rate(client):
    low, high = understanding.wilson(3, 4)
    assert low < 0.75 < high
    assert understanding.wilson(0, 0) is None
    # The Teach a Model study reuses it, with an exact McNemar test and ChartQA's relaxed match.
    assert teach.mcnemar([True] * 5, [True] * 5)["p"] == 1.0
    assert teach.mcnemar([False] * 10, [True] * 10) == dict(baseOnly=0, tunedOnly=10, p=2 / 1024)
    assert teach.relaxed_match("104", ["100"]) and not teach.relaxed_match("106", ["100"])
    assert teach.relaxed_match("Yes.", ["yes"]) and not teach.relaxed_match("No", ["Yes"])
    assert teach._split_counts(("a", "b")) == [15, 15] and sum(teach._split_counts(("a", "b", "c", "d"))) == 30
    # The guessing floor: always giving each question type's most common answer.
    tasks = [dict(family="f", questionType="q", referenceAnswer=a) for a in "AAB"] + [dict(family="g", questionType="q", referenceAnswer="Yes")]
    assert teach.floor(tasks) == 3 / 4 and teach.floor([]) is None
    # The dataset card: answer formats, balance against an even split, and repeats inside training.
    assert [teach_card.answer_format(a) for a in ("Yes", "B", "12", "Coral")] == ["Yes / No", "Letter", "Number", "Word or label"]
    rows = teach_card.balance([dict(family="f", questionType="q", referenceAnswer=a) for a in "AAAB"])
    assert rows[0]["topShare"] == 0.75 and teach_card.lopsided(rows[0])
    assert not teach_card.lopsided(dict(topShare=0.51, distinctAnswers=2))
    copies = [dict(family="f", questionType="q", imageSha256="x", diagram={"n": 1})] * 2
    assert teach_card.duplicates(copies) == dict(images=1, data=1, where={"f / q": 2})
    # Reply habits: one fixed reply, and a family no reply ever answered in format.
    assert teach.habit(["A.", "A", "B"], ["correct", "correct", "incorrect"]) == dict(reply="A", share=2 / 3, unscorable=0)
    fixed = dict(base=dict(n=2), tuned=dict(n=2), habits=dict(base=dict(share=1.0, unscorable=2), tuned=dict(share=0.5, unscorable=2)))
    assert teach.reading(dict(f=fixed)) == dict(threshold=0.7, families=1, fixedBase=1, fixedTuned=0, neverInFormat=["f"])
    # The Trust Audit: Cohen's kappa, and a word model that cannot beat the most common answer on uninformative words.
    assert trust_audit.kappa(list("aabb"), list("aabb")) == 1.0 and trust_audit.kappa(list("abab"), list("aabb")) == 0.0
    # The stored human agreement is what the committed labels give, so it cannot be edited by hand.
    human = trust_audit.compare_labels(trust_audit.HUMAN_LABELS)
    assert json.loads(trust_audit.REPORT.read_text(encoding="utf-8"))["humanCheck"] == human
    assert human["agreed"] + len(human["disagreements"]) == human["items"] == 100
    rows = [dict(family="f", questionType="q", prompt="Same words", answer=a) for a in "AAB"]
    # A run that says Yes to everything is graded exactly like the always-Yes rule.
    mode = dict(mode=trust_audit.CONTROLLED_MODE)
    pair = {i: dict(id=i, experimentId="x", seed="s", taskIndex=n, questionType="reachability", family="network-diagrams",
                    referenceAnswer=a, misconceptionAnswers=[], configuration=mode) for n, (i, a) in enumerate((("y", "Yes"), ("n", "No")))}
    run = dict(experimentId="x", model="m", createdAt="2026-12-16", results=[dict(taskId="y", status="correct"), dict(taskId="n", status="incorrect")])
    (bench,) = trust_audit.benchmark_rules(pair, [run])
    assert [(r["name"], r["correct"]) for r in bench["rows"]] == [("always Yes", 1), ("always No", 1), ("m", 1)]
    assert bench["rows"][2]["sameAsAlwaysYes"]
    assert trust_audit.text_only(rows, rows)["textOnly"] == trust_audit.text_only(rows, rows)["majority"] == 2
    # The results page shows the rule fixed before training, before and after a run is graded.
    study = client.get("/api/studies/teach").json()
    assert study["status"] in ("pending", "graded") and study["preregistration"]["success"].startswith("Tuned is at least 5")
    # Every headline the README quotes is the one the saved results give, so the numbers cannot drift apart.
    from backend import headline
    items, _ = headline.facts()
    assert headline.check(headline.README.read_text(encoding="utf-8"), items) == []
    assert headline.check("nothing quoted", items), "the check must catch a missing figure"
    # The committed answer key is the pre-registered split, so the replies can be graded from a fresh clone.
    key = [json.loads(line) for line in teach.KEY.read_text(encoding="utf-8").splitlines()]
    splits = {name: [row for row in key if row["split"] == name] for name in ("train", "seen", "held-out")}
    assert teach.fingerprint(splits) == json.loads(teach.MANIFEST.read_text(encoding="utf-8"))["fingerprint"]
    # The Method page reads the saved Trust Audit; nothing tricky may be graded correct.
    audit = client.get("/api/studies/trust-audit").json()
    assert audit["stress"]["falseAccepts"] == [] and audit["replay"]["reproduced"] > 0


def test_pixel_reader_recovers_the_answer_without_the_graph(client):
    store = client.app.state.store
    for kind in ("reachability", "failover-route"):
        for task in store.tasks(_generate(client, "network-diagrams", kind, seed="pixels")):
            png = (store.images / f"{task['id']}.png").read_bytes()
            assert read_network_png(png)["answer"] == task["referenceAnswer"]
            assert check_against_graph(task["diagram"], BytesIO(png)) == []


def test_pixel_reader_flags_a_graph_the_picture_does_not_show(client):
    store = client.app.state.store
    task = store.tasks(_generate(client, "network-diagrams", "reachability", seed="tamper"))[0]
    png = (store.images / f"{task['id']}.png").read_bytes()
    altered = deepcopy(task["diagram"])
    altered["edges"][0]["status"] = "inactive" if altered["edges"][0]["status"] == "active" else "active"
    assert any("links" in problem for problem in check_against_graph(altered, BytesIO(png)))
    blank = BytesIO()
    Image.new("RGB", Image.open(BytesIO(png)).size, "white").save(blank, format="PNG")
    assert check_against_graph(task["diagram"], BytesIO(blank.getvalue()))


def test_manifest_is_required(tmp_path, monkeypatch):
    monkeypatch.setattr(understanding, "MANIFEST", tmp_path / "understanding.json")
    with pytest.raises(SystemExit):
        understanding.manifest()
    (tmp_path / "understanding.json").write_text(json.dumps({"combinations": []}), encoding="utf-8")
    assert understanding.manifest() == {"combinations": []}
