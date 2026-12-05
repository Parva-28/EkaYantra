from base64 import b64decode
import json

from fastapi.testclient import TestClient
import httpx

from backend.main import create_app
from backend.nvidia_vision import MODEL, PROVIDER, URL, NvidiaVision


def test_nvidia_routes_save_verified_response_and_stop_on_rate_limit(tmp_path, monkeypatch):
    app = create_app(tmp_path)
    requests = []
    tasks = []
    original_predict = NvidiaVision.predict

    def reply(request):
        index = len(requests)
        task = tasks[index]
        body = json.loads(request.content)
        assert str(request.url) == URL
        assert request.headers["authorization"] == "Bearer nvidia-test-key"
        assert body["model"] == MODEL
        assert "reasoning_effort" not in body
        messages = body["messages"]
        assert len(messages) == 1 and messages[0]["role"] == "user"
        text, image = messages[0]["content"]
        assert text == {"type": "text", "text": task["question"] + "\n\nAnswer with one word, Yes or No."}
        assert image["type"] == "image_url"
        header, encoded = image["image_url"]["url"].split(",", 1)
        assert header == "data:image/png;base64"
        assert b64decode(encoded, validate=True) == (tmp_path / "images" / f"{task['id']}.png").read_bytes()
        requests.append(request)
        if index:
            return httpx.Response(429, json={"error": "nvidia-test-key"})
        return httpx.Response(200, json={
            "id": "test-reply", "model": MODEL,
            "choices": [{"finish_reason": "stop", "message": {"content": task["referenceAnswer"]}}],
            "usage": {"total_tokens": 42},
        })

    def predict(provider, _, *args):
        with httpx.Client(transport=httpx.MockTransport(reply)) as transport:
            return original_predict(provider, transport, *args)

    monkeypatch.setattr(NvidiaVision, "predict", predict)
    with TestClient(app) as client:
        def provider_status():
            return next(item["status"] for item in client.get("/api/models").json() if item["provider"] == PROVIDER)

        assert provider_status() == "Missing configuration"
        options = client.get("/api/evaluation/options").json()
        assert options["nvidiaModel"] == MODEL and MODEL not in options["models"]
        monkeypatch.setenv("NVIDIA_API_KEY", "nvidia-test-key")
        assert provider_status() == "Configured"
        assert MODEL in client.get("/api/evaluation/options").json()["models"]
        generation = client.post("/api/experiments/generate", headers={"Idempotency-Key": "nvidia-generate"}, json={
            "name": "NVIDIA adapter test", "family": "network-diagrams", "questionType": "reachability",
            "difficulty": "medium", "taskCount": 1, "seed": "nvidia-test", "mode": "controlled-network-benchmark",
        })
        assert generation.status_code == 200, generation.text
        path = f"/api/experiments/{generation.json()['id']}"
        tasks.extend(client.get(path).json()["tasks"])
        headers = {"Idempotency-Key": "nvidia-evaluate"}
        submitted = client.post(path + "/evaluations", headers=headers, json={"model": MODEL})
        assert submitted.status_code == 202, submitted.text
        replay = client.post(path + "/evaluations", headers=headers, json={"model": MODEL})
        assert replay.json()["id"] == submitted.json()["id"]
        assert provider_status() == "Last check failed"
    assert len(requests) == 2
    with TestClient(create_app(tmp_path)) as reopened:
        response = reopened.get(path + "/evaluations")
        run = response.json()[0]
        assert run["provider"] == PROVIDER and run["providerApi"] == "chat/completions"
        assert run["status"] == "partial"
        first, failed = run["results"]
        assert first["status"] == "correct"
        assert first["rawResponse"] == tasks[0]["referenceAnswer"]
        assert first["imageSha256"] == tasks[0]["imageSha256"]
        assert first["providerModel"] == MODEL and first["usage"] == {"total_tokens": 42}
        assert failed["status"] == "error" and "HTTP 429" in failed["error"]
        assert "nvidia-test-key" not in response.text

def test_nvidia_validation_message_is_actionable_and_private():
    from backend.nvidia_vision import validation_message

    for status, body, expected in (
        (400, {"detail": "image_url cannot decode image: SECRET"}, "image input"),
        (400, {"error": {"message": "invalid model SECRET"}}, "model ID"),
        (413, {}, "size limit"),
        (422, {"detail": "unexpected reasoning_effort SECRET"}, "setting"),
        (400, {"message": "SECRET"}, "no recognized"),
    ):
        msg = validation_message(httpx.Response(status, json=body))
        assert expected in msg and "SECRET" not in msg
