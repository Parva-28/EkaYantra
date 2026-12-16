import copy
from concurrent.futures import ThreadPoolExecutor
import json
import re

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from backend.families.networks import MARKED_FAILURE
from backend.generation import generate_batch, generate_graph
from backend.main import create_app
from backend.rendering import check_layout, render_question, render_explanation
from backend.service import generate_experiment
from backend.storage import Store
from backend import service, verification


CONFIG = dict(name="Acceptance batch", family="network-diagrams", questionType="reachability", difficulty="medium", taskCount=10, seed="acceptance-42", notes="")


@pytest.mark.parametrize("edges,expected", [([], False), ([{"from": "a", "to": "b", "status": "active"}], True), ([{"from": "b", "to": "a", "status": "active"}], True), ([{"from": "a", "to": "b", "status": "failed"}], False)])
def test_reachable_unreachable_isolated_and_undirected(tmp_path, edges, expected):
    graph = dict(nodes=[{"id": "a"}, {"id": "b"}, {"id": "isolated"}], edges=edges, source="a", target="b")
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(graph))
    evidence = verification.verify_saved_graph(path)
    assert evidence["agreed"]
    assert evidence["networkx"]["reachable"] is expected
    assert evidence["bfs"]["reachable"] is expected
    assert "isolated" not in evidence["bfs"]["visited"]


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_seed_layout_and_answer_variety(difficulty):
    graphs = generate_batch("repro-123", difficulty, 25)
    assert graphs == generate_batch("repro-123", difficulty, 25)
    assert graphs != generate_batch("other-123", difficulty, 25)
    assert len({json.dumps(g, sort_keys=True) for g in graphs}) == 25
    assert {verification.networkx_reference(g)["reachable"] for g in graphs} == {True, False}
    assert all(check_layout(g)["passed"] for g in graphs)
    # Pie shares must be constructible at every level: three slices once looped forever when the winner drew under 42%.
    for pie in generate_batch("repro-123", difficulty, 25, family="bar-pie-charts", question_type="pie-share"):
        top, second = sorted(pie["shares"], reverse=True)[:2]
        assert sum(pie["shares"]) == 100 and top - second >= 12


def test_easy_disconnecting_link_supports_maximum_batch():
    graphs = generate_batch("milestone-1129", "easy", 25, question_type="disconnecting-link")
    assert len(graphs) == len({json.dumps(graph, sort_keys=True) for graph in graphs}) == 25
    for graph in graphs:
        reference = verification.networkx_reference(graph)
        assert len(reference["criticalEdgeIds"]) == 1
        assert reference == verification.independent_bfs(graph)


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_failover_marks_a_real_failure_without_revealing_the_answer(tmp_path, difficulty):
    graphs = generate_batch("milestone-1129", difficulty, 10, question_type="failover-route")
    path = tmp_path / "question.png"
    marker = tuple(bytes.fromhex(MARKED_FAILURE[1:]))
    for graph in graphs:
        marked, = [edge for edge in graph["edges"] if edge.get("markedFailed")]
        assert marked["id"] == graph["failedEdgeId"]
        assert marked["status"] == "failed"
        render_question(graph, path)
        nodes = {node["id"]: node for node in graph["nodes"]}
        start, end = nodes[marked["from"]], nodes[marked["to"]]
        midpoint = ((start["x"] + end["x"]) // 2, (start["y"] + end["y"]) // 2)
        with Image.open(path) as image:
            assert image.getpixel(midpoint) == marker
            assert (22, 130, 74) not in image.getdata()
        restored = copy.deepcopy(graph)
        next(edge for edge in restored["edges"] if edge["id"] == marked["id"])["status"] = "active"
        assert verification.independent_bfs(restored)["reachable"]


def test_checker_disagreement_rejects_whole_batch_and_saves_evidence(tmp_path, monkeypatch):
    store = Store(tmp_path)
    real = verification.independent_bfs
    def wrong(graph):
        result = real(graph)
        result["reachable"] = not result["reachable"]
        return result
    monkeypatch.setattr(verification, "independent_bfs", wrong)
    with pytest.raises(verification.VerificationError):
        generate_experiment(store, CONFIG, "disagreement-1")
    assert store.experiments() == store.tasks() == []
    assert list(store.images.iterdir()) == []
    with store.connect() as db:
        evidence = json.loads(db.execute("SELECT evidence FROM rejections").fetchone()[0])
    assert evidence["agreed"] is False
    assert evidence["networkx"]["reachable"] != evidence["bfs"]["reachable"]

    # The same rule holds outside networks: a bar chart whose second checker disagrees is rejected too.
    # (Found by backend/mutation_check.py: skipping the bar/pie agreement check used to go unnoticed.)
    from backend.families import bar_pie
    real_bar = bar_pie._independent_eval
    def wrong_bar(spec):
        result = real_bar(spec)
        result["answerText"] = "not " + result["answerText"]
        return result
    monkeypatch.setattr(bar_pie, "_independent_eval", wrong_bar)
    bar = dict(CONFIG, family="bar-pie-charts", questionType="bar-comparison", taskCount=3)
    with pytest.raises(verification.VerificationError):
        generate_experiment(store, bar, "disagreement-2")
    assert store.experiments() == store.tasks() == []
    assert list(store.images.iterdir()) == []


def test_partial_render_failure_rolls_back_and_can_retry(tmp_path, monkeypatch):
    store = Store(tmp_path)
    real = service.render_question
    calls = 0
    def fail_second(graph, path):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("Injected disk failure")
        return real(graph, path)
    monkeypatch.setattr(service, "render_question", fail_second)
    with pytest.raises(OSError):
        generate_experiment(store, CONFIG, "retry-key-1")
    assert store.experiments() == store.tasks() == []
    assert not list(store.images.iterdir())
    monkeypatch.setattr(service, "render_question", real)
    assert generate_experiment(store, CONFIG, "retry-key-1")["taskCount"] == 10


def test_network_raster_audit_rejects_missing_labels_and_links(tmp_path, monkeypatch):
    store = Store(tmp_path)

    def blank_question(graph, path):
        Image.new("RGB", (graph["width"], graph["height"]), "white").save(path)

    monkeypatch.setattr(service, "render_question", blank_question)
    with pytest.raises(ValueError, match="Missing rendered label.*Missing rendered link"):
        generate_experiment(store, CONFIG, "blank-question")
    assert store.experiments() == []
    assert list(store.images.iterdir()) == []


def test_model_image_has_no_answer_overlays(tmp_path):
    graph = generate_graph("overlay-42", "hard", 0)
    clean = tmp_path / "clean.png"
    poisoned = tmp_path / "poisoned.png"
    proof = tmp_path / "proof.png"
    render_question(graph, clean)
    graph.update(highlightPath=[n["id"] for n in graph["nodes"]], highlightEdgeId=graph["edges"][0]["id"],
                 disconnectedNodeIds=[graph["target"]], referenceAnswer="THE ANSWER", explanation="SECRET PROOF")
    render_question(graph, poisoned)
    assert clean.read_bytes() == poisoned.read_bytes()
    evidence = {"networkx": verification.networkx_reference(graph), "bfs": verification.independent_bfs(graph)}
    render_explanation(graph, evidence, proof)
    assert clean.read_bytes() != proof.read_bytes()
    clean_pixels = set(Image.open(clean).getdata())
    proof_pixels = set(Image.open(proof).getdata())
    assert (22, 130, 74) not in clean_pixels  # proof green
    assert (22, 130, 74) in proof_pixels
    assert Image.open(clean).info == {}  # no hidden answer metadata


def test_layout_rejects_overlap_long_labels_and_crossing_edges():
    graph = generate_graph("layout-42", "medium", 0)
    bad = copy.deepcopy(graph)
    bad["nodes"][1].update(x=bad["nodes"][0]["x"], y=bad["nodes"][0]["y"])
    assert not check_layout(bad)["passed"]
    bad = copy.deepcopy(graph)
    bad["nodes"][0]["label"] = "Very long obscured label " * 10
    assert not check_layout(bad)["passed"]
    bad = copy.deepcopy(graph)
    bad["edges"] = [{"from": "n0", "to": "n4", "status": "active"}, {"from": "n1", "to": "n3", "status": "active"}]
    assert not check_layout(bad)["passed"]


def test_api_persistence_reproducibility_and_model_input(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        result = client.post("/api/experiments/generate", json=CONFIG, headers={"Idempotency-Key": "api-batch-1"})
        assert result.status_code == 200, result.text
        record = result.json()
        assert record["taskCount"] == len(record["taskIds"]) == 10
        tasks = client.get(f"/api/experiments/{record['id']}").json()["tasks"]
        assert all(t["answerVerification"]["agreed"] and t["layoutValidation"]["passed"] for t in tasks)
        for task in tasks:
            assert re.fullmatch(r"[0-9a-f]{32}", task["id"])
            model = client.get(f"/api/tasks/{task['id']}/model-input").json()
            assert set(model) == {"question", "instructions", "image"}
            image = client.get(model["image"])
            assert image.status_code == 200
            assert f"{task['id']}.png" in image.headers["content-disposition"]
        again = client.post("/api/experiments/generate", json=CONFIG, headers={"Idempotency-Key": "api-batch-1"}).json()
        assert again == record
        assert client.post("/api/experiments/generate", json={**CONFIG, "seed": "changed"}, headers={"Idempotency-Key": "api-batch-1"}).status_code == 409
        second = client.post("/api/experiments/generate", json=CONFIG, headers={"Idempotency-Key": "api-batch-2"}).json()
        tasks2 = client.get(f"/api/experiments/{second['id']}").json()["tasks"]
        assert [t["diagram"] for t in tasks] == [t["diagram"] for t in tasks2]
        assert [t["imageSha256"] for t in tasks] == [t["imageSha256"] for t in tasks2]
        assert [t["answerVerification"] for t in tasks] == [t["answerVerification"] for t in tasks2]
    with TestClient(create_app(tmp_path)) as restarted:
        assert restarted.get(f"/api/experiments/{record['id']}").json()["tasks"] == tasks
        assert restarted.get(tasks[0]["questionImage"]).status_code == 200
        assert restarted.get("/api/experiments/missing").status_code == 404


@pytest.mark.parametrize("change", [{"taskCount": 0}, {"taskCount": 26}, {"taskCount": 1.5}, {"taskCount": True}, {"name": "   "}, {"seed": "../bad"}, {"seed": "x"*81}, {"questionType": "unknown-type"}, {"difficulty": "impossible"}, {"family": "object-scenes"}, {"family": "financial-charts", "questionType": "reachability"}])
def test_invalid_inputs(tmp_path, change):
    with TestClient(create_app(tmp_path)) as client:
        result = client.post("/api/experiments/generate", json={**CONFIG, **change}, headers={"Idempotency-Key": "invalid-test"})
        assert result.status_code == 422
        assert client.get("/api/experiments").json() == []


def test_concurrent_duplicate_submissions(tmp_path):
    store = Store(tmp_path)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: generate_experiment(store, CONFIG, "same-request-key"), range(2)))
    assert results[0] == results[1]
    assert len(store.experiments()) == 1
    assert len(store.tasks()) == 10


@pytest.mark.parametrize(
    "family,qtype",
    [
        ("network-diagrams", "reachability"),
        ("network-diagrams", "failover-route"),
        ("network-diagrams", "disconnecting-link"),
        ("network-diagrams", "shortest-route"),
        ("network-diagrams", "minimum-cut"),
        ("financial-charts", "trend"),
        ("financial-charts", "threshold"),
        ("financial-charts", "comparison"),
        ("financial-charts", "candlestick"),
        ("object-scenes", "counting"),
        ("object-scenes", "occlusion"),
        ("object-scenes", "relative-position"),
        ("bar-pie-charts", "bar-comparison"),
        ("bar-pie-charts", "bar-difference"),
        ("bar-pie-charts", "pie-share"),
        ("table-grids", "cell-lookup"),
        ("table-grids", "row-aggregate"),
        ("table-grids", "schedule-free"),
        ("flowcharts", "decision-trace"),
        ("flowcharts", "branch-count"),
        ("geometry-grids", "grid-path"),
        ("geometry-grids", "grid-area"),
        ("geometry-grids", "grid-symmetry"),
    ],
)
def test_all_families_generate_verify_render_and_isolate_overlays(tmp_path, family, qtype):
    cfg = dict(
        name=f"Batch {family} {qtype}",
        family=family,
        questionType=qtype,
        difficulty="medium",
        taskCount=4,
        seed=f"seed-{qtype}",
        notes="",
    )
    with TestClient(create_app(tmp_path)) as client:
        res1 = client.post("/api/experiments/generate", json=cfg, headers={"Idempotency-Key": f"k1-{family}-{qtype}"})
        assert res1.status_code == 200, res1.text
        rec1 = res1.json()
        assert rec1["taskCount"] == 4
        detail = client.get(f"/api/experiments/{rec1['id']}").json()
        assert len(detail["tasks"]) == 4
        for task in detail["tasks"]:
            assert task["answerVerification"]["agreed"] is True
            assert task["layoutValidation"]["passed"] is True
            clean_path = tmp_path / "images" / f"{task['id']}.png"
            expl_path = tmp_path / "images" / f"{task['id']}.explanation.png"
            clean_pixels = set(Image.open(clean_path).getdata())
            expl_pixels = set(Image.open(expl_path).getdata())
            assert (22, 130, 74) not in clean_pixels
            assert (22, 130, 74) in expl_pixels

        # Reproducibility with identical seed & settings
        res2 = client.post("/api/experiments/generate", json=cfg, headers={"Idempotency-Key": f"k2-{family}-{qtype}"})
        assert res2.status_code == 200
        detail2 = client.get(f"/api/experiments/{res2.json()['id']}").json()
        assert [t["imageSha256"] for t in detail["tasks"]] == [t["imageSha256"] for t in detail2["tasks"]]
        assert [t["referenceAnswer"] for t in detail["tasks"]] == [t["referenceAnswer"] for t in detail2["tasks"]]

        # Export & delete
        exp_resp = client.get(f"/api/experiments/{rec1['id']}/export")
        assert exp_resp.status_code == 200
        assert len(exp_resp.json()["tasks"]) == 4
        del_resp = client.delete(f"/api/experiments/{rec1['id']}")
        assert del_resp.status_code == 200
        assert client.get(f"/api/experiments/{rec1['id']}").status_code == 404

