"""Evaluation contract tests using a local HTTP transport."""
import base64
from io import BytesIO
import json
from zipfile import ZipFile

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.evaluation import LocalVision, OpenRouter, ProviderError
from backend.main import create_app

CONFIG = {
    "name": "Evaluation acceptance", "family": "network-diagrams",
    "questionType": "minimum-cut", "difficulty": "medium", "taskCount": 4,
    "seed": "directed-acceptance",
}


@pytest.mark.parametrize("limit", [1024, 4096])
def test_evaluation_payload_scoring_idempotency_and_restart(tmp_path, monkeypatch, limit):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only-key")
    monkeypatch.setenv("EKAYANTRA_VISION_MODELS", "test/vision-a,test/vision-b")
    actual_predict = OpenRouter.predict
    requests = []
    tasks = []

    def mock_provider(request):
        index = len(requests)
        task = tasks[index]
        body = json.loads(request.content)
        assert request.url.path == "/api/v1/responses"
        assert "previous_response_id" not in body
        assert len(body["input"]) == 1
        assert body["input"][0]["role"] == "user"
        parts = body["input"][0]["content"]
        assert body["model"] == "test/vision-a"
        assert body["max_output_tokens"] == limit
        assert body["stream"] is body["store"] is False
        assert [part["type"] for part in parts] == ["input_text", "input_image"]
        assert request.headers["authorization"] == "Bearer test-only-key"
        assert parts[0]["text"] == f"{task['question']}\n\n{task['assumptions']}\n\nReply with a single number."
        prefix, encoded = parts[1]["image_url"].split(",", 1)
        assert prefix == "data:image/png;base64"
        assert parts[1]["detail"] == "auto"
        image = base64.b64decode(encoded, validate=True)
        assert image == (tmp_path / "images" / f"{task['id']}.png").read_bytes()
        requests.append(task["id"])
        if index == 3:
            return httpx.Response(429, json={"error": "test-only-key must not be logged or returned"})
        response = "999" if index == 1 else task["referenceAnswer"]
        return httpx.Response(200, json={
            "id": f"response-{index}", "model": "test/vision-a",
            "status": "incomplete" if index == 2 else "completed",
            "incomplete_details": {"reason": "max_output_tokens"} if index == 2 else None,
            "output": [
                {"type": "reasoning", "summary": [{"type": "summary_text", "text": "Ignored reasoning"}]},
                {"type": "message", "role": "assistant", "content": [
                    {"type": "output_text", "text": response},
                ]},
            ],
            "usage": {"input_tokens": 80, "output_tokens": 20, "total_tokens": 100, "cost": 0.001},
        })

    def predict(provider, _, *args):
        with httpx.Client(transport=httpx.MockTransport(mock_provider)) as http:
            return actual_predict(provider, http, *args)

    monkeypatch.setattr(OpenRouter, "predict", predict)
    with TestClient(create_app(tmp_path)) as client:
        options = client.get("/api/evaluation/options")
        assert options.json()["provider"] == "OpenRouter"
        assert options.json()["models"] == ["test/vision-a", "test/vision-b"]
        record = client.post("/api/experiments/generate", json=CONFIG, headers={"Idempotency-Key": "gen-directed"}).json()
        path = f"/api/experiments/{record['id']}"
        tasks.extend(client.get(path).json()["tasks"])
        assert len(tasks) == 4
        headers = {"Idempotency-Key": "eval-directed"}
        payload = {"model": "test/vision-a"}
        if limit != 1024:
            payload["maxOutputTokens"] = limit
        queued = client.post(f"{path}/evaluations", json=payload, headers=headers)
        assert queued.status_code == 202
        assert queued.json()["status"] == "queued"
        assert queued.json()["requestSettings"]["maxOutputTokens"] == limit
        replay = client.post(f"{path}/evaluations", json=payload, headers=headers)
        assert replay.json()["id"] == queued.json()["id"]
        assert len(requests) == 4
        assert client.post(f"{path}/evaluations", json={"model": "test/vision-b"}, headers=headers).status_code == 409
        assert client.post(f"{path}/evaluations", json={"model": "unconfigured"}, headers=headers).status_code == 422
        runs = client.get(f"{path}/evaluations").json()
        assert runs[0]["status"] == "partial"
        assert runs[0]["summary"] == {"correct": 1, "incorrect": 1, "unscorable": 1, "error": 1}
        assert runs[0]["providerApi"] == "responses"
        assert runs[0]["results"][2]["finishReason"] == "max_output_tokens"
        assert runs[0]["results"][2]["parsedAnswer"] is None
        assert runs[0]["results"][0]["usage"] == {
            "prompt_tokens": 80, "completion_tokens": 20, "total_tokens": 100, "cost": 0.001,
        }
        assert "Ignored reasoning" not in json.dumps(runs)
        assert "test-only-key" not in json.dumps(runs)
        assert client.get(path).json()["experiment"]["evaluationStatus"] == "evaluated"
        archive = client.get(f"{path}/benchmark")
        assert archive.status_code == 200
        with ZipFile(BytesIO(archive.content)) as bundle:
            manifest = [json.loads(line) for line in bundle.read("tasks.jsonl").splitlines()]
            assert len(manifest) == len(tasks)
            assert set(bundle.namelist()) == {"tasks.jsonl", *(item["image"] for item in manifest)}
            for row, task in zip(manifest, tasks, strict=True):
                assert set(row) == {"taskId", "question", "instructions", "answerFormat", "image", "imageSha256"}
                assert bundle.read(row["image"]) == client.get(task["questionImage"]).content

    monkeypatch.delenv("OPENROUTER_API_KEY")
    with TestClient(create_app(tmp_path)) as restarted:
        assert restarted.get("/api/evaluation/options").json()["models"] == []
        assert restarted.get(f"{path}/export").json()["evaluations"] == runs
        assert restarted.post(f"{path}/evaluations", json={"model": "test/vision-a"}, headers=headers).status_code == 503
        assert restarted.delete(path).status_code == 200
        assert restarted.get(f"{path}/evaluations").status_code == 404


def test_minimum_cut_matches_independent_bfs_and_covers_multiple_answers():
    from backend.families.networks import independent_bfs, networkx_reference
    from backend.generation import generate_batch

    for difficulty in ("easy", "medium", "hard"):
        graphs = generate_batch("directed-acceptance", difficulty, 25, question_type="minimum-cut")
        assert graphs == generate_batch("directed-acceptance", difficulty, 25, question_type="minimum-cut")
        assert all(graph["directed"] for graph in graphs)
        answers = [networkx_reference(graph)["cutSize"] for graph in graphs]
        assert {1, 2} <= set(answers)
        for graph, answer in zip(graphs, answers, strict=True):
            cut = set(independent_bfs(graph)["cutEdgeIds"])
            assert len(cut) == answer
            disabled = dict(graph, edges=[dict(edge, status="failed") if edge["id"] in cut else edge
                                          for edge in graph["edges"]], questionType="reachability")
            assert not independent_bfs(disabled)["reachable"]


def test_key_pool_switches_only_for_the_next_task(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEYS", " primary, standby, primary, third ")
    monkeypatch.setenv("OPENROUTER_API_KEY", "legacy")
    responses = iter([
        httpx.Response(401),
        httpx.Response(402, json={"error": {"metadata": {"limit_source": "openrouter_key_limit"}}}),
        httpx.Response(200, json={"status": "completed", "output_text": "Yes"}),
    ])
    sent = []

    def reply(request):
        sent.append(request.headers["authorization"])
        return next(responses)

    provider = OpenRouter()
    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        for expected_key in ("primary", "standby"):
            with pytest.raises(ProviderError) as raised:
                provider.predict(client, "test/model", "Question", b"png")
            assert not raised.value.stop
            assert sent[-1] == f"Bearer {expected_key}"
        assert provider.predict(client, "test/model", "Question", b"png")["prediction"] == "Yes"
    assert sent == ["Bearer primary", "Bearer standby", "Bearer third"]


@pytest.mark.parametrize("status", [402, 429])
def test_shared_limits_stop_without_switching_keys(monkeypatch, status):
    monkeypatch.setenv("OPENROUTER_API_KEYS", "primary,standby")
    calls = []

    def reply(request):
        calls.append(request.headers["authorization"])
        return httpx.Response(status, json={"error": {"message": "provider detail"}})

    provider = OpenRouter()
    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(ProviderError) as raised:
            provider.predict(client, "test/model", "Question", b"png")
        assert raised.value.stop
    assert calls == ["Bearer primary"]
    assert "provider detail" not in str(raised.value)


def test_free_only_filters_models_and_caps_all_request_prices(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEYS", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "local-test")
    monkeypatch.setenv("EKAYANTRA_FREE_ONLY", "1")
    monkeypatch.setenv("EKAYANTRA_VISION_MODELS", "test/paid,test/vision:free,openrouter/free")
    provider = OpenRouter()
    assert provider.options()["models"] == ["test/vision:free"]
    sent = []

    def reply(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"status": "completed", "output_text": "Yes"})

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(ProviderError, match="explicitly free"):
            provider.predict(client, "test/paid", "Question", b"png")
        assert not sent
        assert provider.predict(client, "test/vision:free", "Question", b"png")["prediction"] == "Yes"
    assert len(sent) == 1
    assert sent[0]["provider"]["max_price"] == {"prompt": 0, "completion": 0, "image": 0, "request": 0}


@pytest.mark.parametrize("empty_limit", [False, True])
def test_direct_grid_answer_uses_saved_reasoning_setting(tmp_path, monkeypatch, empty_limit):
    model = "nvidia/nemotron-3.5-super-vl:free"
    monkeypatch.setenv("OPENROUTER_API_KEY", "local-test")
    monkeypatch.setenv("EKAYANTRA_VISION_MODELS", model)
    monkeypatch.setenv("EKAYANTRA_FREE_ONLY", "1")
    predict = OpenRouter.predict

    def transport(request):
        payload = json.loads(request.content)
        assert payload["reasoning"] == {"effort": "none"}
        if empty_limit:
            return httpx.Response(200, json={"status": "incomplete", "output_text": "", "incomplete_details": {"reason": "max_output_tokens"}})
        assert payload["max_output_tokens"] == 4096
        assert all(price == 0 for price in payload["provider"]["max_price"].values())
        return httpx.Response(200, json={"status": "completed", "output_text": "Yes"})

    def predict_locally(provider, _, *args):
        with httpx.Client(transport=httpx.MockTransport(transport)) as client:
            return predict(provider, client, *args)

    monkeypatch.setattr(OpenRouter, "predict", predict_locally)
    with TestClient(create_app(tmp_path)) as client:
        grid = dict(CONFIG, family="geometry-grids", questionType="grid-path", taskCount=3)
        exp = client.post("/api/experiments/generate", json=grid, headers={"Idempotency-Key": "grid-test"}).json()
        url = f"/api/experiments/{exp['id']}/evaluations"
        headers = {"Idempotency-Key": "grid-direct-test"}
        body = {"model": model, "reasoningEffort": "none", "maxOutputTokens": 4096, "stopOnEmptyLimit": True}
        assert client.post(url, json=body, headers=headers).status_code == 202
        saved, = client.get(url).json()
        assert saved["requestSettings"]["reasoningEffort"] == "none"
        if empty_limit:
            assert saved["status"] == "partial" and saved["stopReason"] == "empty-output-limit"
            assert len(saved["results"]) == saved["summary"]["unscorable"] == 1
            assert saved["metrics"]["accuracy"]["missing"] == 2
        else:
            assert len(saved["results"]) == 3
            assert saved["results"][0]["status"] in {"correct", "incorrect"}
        del body["reasoningEffort"]
        assert client.post(url, json=body, headers=headers).status_code == 409

def test_local_model_selection_tracks_loaded_runtimes(tmp_path, monkeypatch):
    monkeypatch.setenv("EKAYANTRA_LOCAL_VISION", "1")
    smol, qwen = LocalVision.model_ids
    active = {qwen: "http://127.0.0.1:8340/v1", smol: "http://127.0.0.1:8341/v1"}
    monkeypatch.setattr(LocalVision, "active_models", classmethod(lambda cls: active))
    with TestClient(create_app(tmp_path)) as client:
        opts = client.get("/api/evaluation/options").json()
        assert opts["localModel"] == qwen and opts["models"] == [qwen, smol]
        assert set(opts["localModels"]) == {qwen, smol}
        active.pop(smol)
        response = client.post("/api/experiments/unknown/evaluations", json={"model": LocalVision.model},
                               headers={"Idempotency-Key": "wrong-local-model"})
        assert response.status_code == 422
        active.clear()
        assert client.get("/api/evaluation/options").json()["models"] == []
        # Only the free hosted build announces that a restart can interrupt live runs.
        assert "hostedDemo" not in client.get("/api/evaluation/options").json()
    monkeypatch.setenv("EKAYANTRA_HOSTED_DEMO", "1")
    with TestClient(create_app(tmp_path / "hosted")) as client:
        assert client.get("/api/evaluation/options").json()["hostedDemo"] is True
