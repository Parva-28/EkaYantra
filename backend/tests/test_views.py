"""Family-aware display views: redrawn from the task data and verified again."""
import base64
import io
import random

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from backend.generation import FAMILY_QUESTION_TYPES
from backend.main import create_app
from backend.views import VIEWS, _verify, build_views, task_views

PNG_PREFIX = "data:image/png;base64,"


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as running:
        yield running


def _tasks(client, family, question_type, seed="views"):
    config = {"name": "Views", "family": family, "questionType": question_type,
              "difficulty": "medium", "taskCount": 4, "seed": seed}
    key = f"views-{family}-{question_type}-{seed}"
    response = client.post("/api/experiments/generate", json=config, headers={"Idempotency-Key": key})
    assert response.status_code == 200, response.text
    return [task for task in client.app.state.store.tasks(response.json()["id"])
            if task.get("verificationStatus") == "verified"]


def _image_size(data_url):
    assert data_url.startswith(PNG_PREFIX)
    return Image.open(io.BytesIO(base64.b64decode(data_url[len(PNG_PREFIX):]))).size


FAMILY_TYPES = [(family, kind) for family in VIEWS for kind in FAMILY_QUESTION_TYPES.get(family, ())]


@pytest.mark.parametrize("family,question_type", FAMILY_TYPES)
def test_every_offered_view_is_a_verified_redraw(client, family, question_type):
    tasks = _tasks(client, family, question_type)
    assert tasks, f"no verified {family} task to redraw"
    for task in tasks[:2]:
        for view in build_views(task):
            assert view["label"] and view["note"] and view["question"]
            assert _image_size(view["image"])[0] > 0
            assert view["answer"]
            assert view["sameAnswer"] == (view["answer"].lower() == str(task["referenceAnswer"]).lower())


def test_bar_chart_swaps_its_axes_and_keeps_the_answer(client):
    task = _tasks(client, "bar-pie-charts", "bar-comparison")[0]
    views = {view["id"]: view for view in build_views(task)}
    assert "horizontal" in views
    assert views["horizontal"]["answer"] == task["referenceAnswer"]
    assert views["horizontal"]["sameAnswer"] is True
    assert "tallest" not in views["horizontal"]["question"]


def test_vehicle_facing_right_keeps_the_wheelbase(client):
    task = _tasks(client, "vehicle-blueprints", FAMILY_QUESTION_TYPES["vehicle-blueprints"][0])[0]
    facing = next(transform for view_id, _, transform in VIEWS["vehicle-blueprints"] if view_id == "facing-right")
    changed, note = facing(dict(task["diagram"]), random.Random(1))
    assert changed["facing"] == "right"
    assert {key: value for key, value in changed.items() if key != "facing"} == task["diagram"]
    assert "wheelbase" in note.lower()
    evidence = _verify(changed)
    assert evidence and evidence["primaryAnswer"] == task["referenceAnswer"]


def test_relabelled_sheet_moves_the_answer_letter(client):
    task = _tasks(client, "house-blueprints", FAMILY_QUESTION_TYPES["house-blueprints"][0])[0]
    relabel = next(transform for view_id, _, transform in VIEWS["house-blueprints"] if view_id == "relabelled")
    changed, note = relabel(dict(task["diagram"]), random.Random(7))
    assert changed["target"] != task["diagram"]["target"]
    assert sorted(changed["labels"]) == sorted(task["diagram"]["labels"])
    assert f"from {task['diagram']['target']} to {changed['target']}" in note
    assert _verify(changed)["primaryAnswer"] == changed["target"]


def _view(family, view_id):
    return next(transform for vid, _, transform in VIEWS[family] if vid == view_id)


def test_river_gauge_in_feet_keeps_the_answer_and_a_new_level_flips_it(client):
    task = _tasks(client, "river-gauges", "water-threshold")[0]
    feet, _ = _view("river-gauges", "feet")(dict(task["diagram"]), random.Random(1))
    assert _verify(feet)["primaryAnswer"] == task["referenceAnswer"]
    level, note = _view("river-gauges", "level")(dict(task["diagram"]), random.Random(1))
    flipped = "No" if task["referenceAnswer"] == "Yes" else "Yes"
    assert _verify(level)["primaryAnswer"] == flipped
    assert f"to {flipped}" in note


def test_river_gauge_view_is_rejected_when_its_png_disagrees(client, monkeypatch):
    task = _tasks(client, "river-gauges", "water-threshold")[0]
    from backend import rendering
    from backend.families import river_gauges
    assert _verify(dict(task["diagram"])) is not None

    def misdrawn(spec, path):  # draws the water 0.5 m higher than the data says
        river_gauges.render(dict(spec, level=spec["level"] + 5), path)
    monkeypatch.setitem(rendering.QUESTION_RENDERERS, "river-gauges", misdrawn)
    assert _verify(dict(task["diagram"])) is None


def test_candlestick_redraws_keep_the_bullish_count(client):
    task = _tasks(client, "financial-charts", "candlestick")[0]
    views = {view["id"]: view for view in build_views(task)}
    assert {"ohlc", "sessions"} <= set(views)
    assert all(views[key]["answer"] == task["referenceAnswer"] for key in ("ohlc", "sessions"))


@pytest.mark.parametrize("family,view_id", [("earthquakes", "shifted"), ("flood-maps", "moved"),
                                            ("chest-phantoms", "side"), ("lab-reports", "result")])
def test_moving_the_evidence_moves_the_answer(client, family, view_id):
    task = _tasks(client, family, FAMILY_QUESTION_TYPES[family][0])[0]
    changed, _ = _view(family, view_id)(dict(task["diagram"]), random.Random(3))
    assert changed["constructionTarget"] != task["referenceAnswer"]
    assert _verify(changed)["primaryAnswer"] == changed["constructionTarget"]


def test_a_view_with_a_wrong_answer_key_is_rejected(client):
    task = _tasks(client, "house-blueprints", FAMILY_QUESTION_TYPES["house-blueprints"][0])[0]
    spec = dict(task["diagram"])
    wrong = next(label for label in spec["labels"] if label != spec["target"])
    assert _verify(dict(spec, target=wrong)) is None


def test_views_route_serves_cached_views_and_rejects_unknown_tasks(client):
    task = _tasks(client, "table-grids", "cell-lookup")[0]
    response = client.get(f"/api/tasks/{task['id']}/views")
    assert response.status_code == 200
    body = response.json()["views"]
    assert body and body == task_views(task)
    assert client.get("/api/tasks/" + "0" * 32 + "/views").status_code == 404
    assert client.get("/api/tasks/not-a-task/views").status_code == 404
