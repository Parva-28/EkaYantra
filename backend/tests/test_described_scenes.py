"""Cloudflare scene storage and the human verification gate."""
from base64 import b64decode, b64encode
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from threading import Event

from fastapi.testclient import TestClient
import httpx
from PIL import Image
import pytest

from backend.described_scenes import CloudflareScenes, SCENE_MODEL
from backend.evaluation import OpenRouter
from backend.main import create_app

PROMPT = "A boy fishing beside a river with his dog at sunset"
HEADERS = {"Idempotency-Key": "scene-submit-1"}
REVIEW = {"question": "Which animal stands beside the boy?", "referenceAnswer": "dog", "confirmed": True, "annotation": {"left":0.1,"right":0.7,"top":0.2,"bottom":0.9}}


def image_reply():
    buffer = BytesIO()
    Image.new("RGB", (32, 24), "#517da0").save(buffer, format="JPEG")
    return httpx.Response(200, json={"success": True, "result": {"image": b64encode(buffer.getvalue()).decode()}})


@pytest.fixture
def cloudflare_settings(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "0" * 32)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "local-mock-cloudflare-token")


def test_generate_review_and_evaluate_one_scene(tmp_path, monkeypatch, cloudflare_settings):
    cloud_calls, vision_calls = [], []
    monkeypatch.delenv("OPENROUTER_API_KEYS", raising=False)
    monkeypatch.delenv("EKAYANTRA_FREE_ONLY", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "local-mock-vision-token")
    monkeypatch.setenv("EKAYANTRA_VISION_MODELS", "mock/vision")
    original_predict = OpenRouter.predict

    def cloud(request):
        assert request.url.path == f"/client/v4/accounts/{'0' * 32}/ai/run/{SCENE_MODEL}"
        assert request.headers["Authorization"] == "Bearer local-mock-cloudflare-token"
        cloud_calls.append(json.loads(request.content))
        return image_reply()

    def openrouter(request):
        body = json.loads(request.content)
        assert body["model"] == "mock/vision"
        vision_calls.append(body)
        return httpx.Response(200, json={"status": "completed", "output_text": " Dog. "})

    def predict(provider, _, *args):
        with httpx.Client(transport=httpx.MockTransport(openrouter)) as client:
            return original_predict(provider, client, *args)

    monkeypatch.setattr(OpenRouter, "predict", predict)
    scene_provider = CloudflareScenes(httpx.MockTransport(cloud))
    with TestClient(create_app(tmp_path, scene_provider=scene_provider)) as client:
        result = client.post("/api/scenes/generate", headers=HEADERS, json={"prompt": f"  {PROMPT}  "})
        assert result.status_code == 201, result.text
        assert cloud_calls == [{"prompt": PROMPT, "steps": 4}]
        record = result.json()
        assert record["verificationStatus"] == "needs-review"
        assert record["scenePrompt"] == PROMPT
        path = f"/api/experiments/{record['id']}"
        task, = client.get(path).json()["tasks"]
        assert task["verificationStatus"] == "needs-review"
        assert task["question"] == task["referenceAnswer"] == ""
        image = client.get(task["questionImage"])
        assert image.status_code == 200 and image.headers["content-type"] == "image/png"
        with Image.open(BytesIO(image.content)) as png:
            assert png.format == "PNG" and png.size == (32, 24)
            assert png.getpixel((12, 12)) == (81, 125, 160)
        assert client.get(f"/api/tasks/{task['id']}/model-input").status_code == 409
        assert client.get(f"/api/tasks/{task['id']}/explanation").content == image.content
        assert client.get(f"{path}/benchmark").status_code == 409
        assert client.post(f"{path}/evaluations", json={"model": "mock/vision"}, headers=HEADERS).status_code == 409
        assert not vision_calls

        replay = client.post("/api/scenes/generate", headers=HEADERS, json={"prompt": PROMPT})
        assert replay.json()["id"] == record["id"] and len(cloud_calls) == 1
        assert client.post("/api/scenes/generate", headers=HEADERS,
                           json={"prompt": "Different prompt"}).status_code == 409

        review_path = f"{path}/scene-review"
        assert client.put(review_path, json={**REVIEW, "confirmed": False}).status_code == 422
        assert client.put(review_path, json={**REVIEW, "referenceAnswer": "  "}).status_code == 422
        assert client.put(review_path, json={k:v for k,v in REVIEW.items() if k != "annotation"}).status_code == 422
        saved = client.put(review_path, json=REVIEW)
        assert saved.status_code == 200, saved.text
        for item in (saved.json()["experiment"], saved.json()["tasks"][0]):
            assert item["verificationStatus"] == "human-verified" and item["reviewedAt"]
        proof = client.get(saved.json()["tasks"][0]["explanationImage"])
        assert proof.status_code == 200 and proof.content != image.content
        assert client.put(review_path, json=REVIEW).json() == saved.json()
        assert client.put(review_path, json={**REVIEW, "referenceAnswer": "cat"}).status_code == 409
        started = client.post(f"{path}/evaluations", json={"model": "mock/vision"}, headers=HEADERS)
        assert started.status_code == 202
        assert len(vision_calls) == 1
        content = vision_calls[0]["input"][0]["content"]
        assert content[0] == {"type": "input_text", "text": REVIEW["question"]}
        assert len(content) == 2
        assert b64decode(content[1]["image_url"].split(",", 1)[1]) == image.content
        run, = client.get(f"{path}/evaluations").json()
        assert run["results"][0]["status"] == "correct"
        assert run["results"][0]["rawResponse"] == " Dog. "
        assert client.get(f"{path}/benchmark").status_code == 200
        assert "local-mock-cloudflare-token" not in client.get(f"{path}/export").text

        new = client.post("/api/scenes/generate", headers={"Idempotency-Key": "scene-submit-2"}, json={"prompt": PROMPT})
        assert new.json()["id"] != record["id"]
        assert new.json()["verificationStatus"] == "needs-review"
        assert len(cloud_calls) == 2

    with TestClient(create_app(tmp_path)) as restarted:
        assert restarted.get(task["questionImage"]).content == image.content
        assert restarted.get(path).json()["experiment"]["verificationStatus"] == "human-verified"
        assert restarted.get(f"{path}/evaluations").json() == [run]


def test_missing_credentials_and_prompt_validation(tmp_path, monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    provider = CloudflareScenes(config_path=tmp_path / ".env.local")
    with TestClient(create_app(tmp_path, scene_provider=provider)) as client:
        for prompt in ("   ", "a" * 2049):
            response = client.post("/api/scenes/generate", headers=HEADERS, json={"prompt": prompt})
            assert response.status_code == 422
        response = client.post("/api/scenes/generate", headers=HEADERS, json={"prompt": "a" * 2048})
        assert response.status_code == 503
        assert "CLOUDFLARE_ACCOUNT_ID" in response.json()["detail"]
        assert client.get("/api/experiments").json() == []


def test_local_credentials_are_read_without_restarting(tmp_path, monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "0" * 32)
    config = tmp_path / ".env.local"
    calls = []

    def cloud(request):
        assert f"/accounts/{'0' * 32}/" in request.url.path
        calls.append(request.headers["Authorization"])
        return image_reply()

    provider = CloudflareScenes(httpx.MockTransport(cloud), config_path=config)
    with TestClient(create_app(tmp_path, scene_provider=provider)) as client:
        assert client.post("/api/scenes/generate", headers=HEADERS, json={"prompt": PROMPT}).status_code == 503
        config.write_text("CLOUDFLARE_ACCOUNT_ID=ignored\nCLOUDFLARE_API_TOKEN='first-mock-token'\n", encoding="utf-8-sig")
        first = client.post("/api/scenes/generate", headers=HEADERS, json={"prompt": PROMPT})
        assert first.status_code == 201 and "first-mock-token" not in first.text
        config.write_text("CLOUDFLARE_API_TOKEN=rotated-mock-token\n", encoding="utf-8")
        second = client.post("/api/scenes/generate", headers={"Idempotency-Key": "rotated-token"}, json={"prompt": PROMPT})
        assert second.status_code == 201 and "rotated-mock-token" not in second.text
    assert calls == ["Bearer first-mock-token", "Bearer rotated-mock-token"]


@pytest.mark.parametrize(("status", "payload", "expected", "text"), [
    (429, {"errors": [{"code": 3036}]}, 429, "quota is exhausted"),
    (429, {"errors": [{"code": 3040}]}, 429, "rate limited"),
    (403, {"errors": [{"code": 3023}]}, 503, "denied the request"),
    (502, {"success": False}, 502, "could not generate"),
    (200, {"success": True, "result": {"image": "%%%" }}, 502, "invalid image"),
])
def test_provider_failure_can_be_retried_deliberately(
    tmp_path, cloudflare_settings, status, payload, expected, text, caplog,
):
    calls = []

    def cloud(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(status, json={**payload, "messages": ["local-mock-cloudflare-token"]})
        return image_reply()

    provider = CloudflareScenes(httpx.MockTransport(cloud))
    with TestClient(create_app(tmp_path, scene_provider=provider)) as client:
        rejected = client.post("/api/scenes/generate", headers=HEADERS, json={"prompt": PROMPT})
        assert rejected.status_code == expected and text in rejected.json()["detail"]
        assert len(calls) == 1
        assert "local-mock-cloudflare-token" not in rejected.text + caplog.text
        assert client.get("/api/tasks").json() == []
        retried = client.post("/api/scenes/generate", headers=HEADERS, json={"prompt": PROMPT})
        assert retried.status_code == 201 and len(calls) == 2


def test_overlapping_submissions_call_cloudflare_once(tmp_path, cloudflare_settings):
    entered, release = Event(), Event()
    calls = []

    def cloud(_):
        calls.append(1)
        entered.set()
        if not release.wait(10):
            raise RuntimeError("The duplicate request did not finish in time")
        return image_reply()

    app = create_app(tmp_path, scene_provider=CloudflareScenes(httpx.MockTransport(cloud)))

    def generate():
        with TestClient(app) as client:
            return client.post("/api/scenes/generate", headers=HEADERS, json={"prompt": PROMPT})

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(generate)
        try:
            assert entered.wait(10)
            assert pool.submit(generate).result(timeout=10).status_code == 409
        finally:
            release.set()
        assert first.result(timeout=10).status_code == 201
    assert len(calls) == 1

