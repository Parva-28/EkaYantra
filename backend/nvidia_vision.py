"""NVIDIA Build's hosted Mistral vision adapter."""
from base64 import b64encode

import httpx

from .evaluation import ProviderError
from .settings import read_settings

MODEL = "mistralai/mistral-large-4-1t-a52b"
PROVIDER = "NVIDIA Build"
URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MAX_TOKENS = 256


def validation_message(response):
    # Provider bodies can echo image data, user prompts or headers. Return fixed messages only.
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    detail = str(payload).lower() if isinstance(payload, (dict, list)) else ""
    prefix = f"NVIDIA Build rejected the request (HTTP {response.status_code}). "
    if response.status_code == 413 or any(word in detail for word in ("too large", "payload size", "image size", "maximum image", "exceeds the limit")):
        return prefix + "The provider reported a size limit. Try a smaller source image in a new task."
    if "reasoning_effort" in detail or "max_tokens" in detail:
        return prefix + "The endpoint rejected a generation setting. Check the model's supported settings."
    if any(word in detail for word in ("image_url", "base64", "image format", "decode image")):
        return prefix + "The endpoint rejected the image input. Test a small generated PNG to isolate the issue."
    if any(word in detail for word in ("model not found", "invalid model", "unknown model", "unsupported model")):
        return prefix + "The endpoint rejected the model ID. Check model availability for this account."
    return prefix + "The provider gave no recognized validation reason. Test one small synthetic diagram before starting another batch."


class NvidiaVision:
    endpoint_name = "chat/completions"

    def __init__(self, model=MODEL, max_tokens=MAX_TOKENS, extra_body=None, reported_models=()):
        self._key = read_settings(("NVIDIA_API_KEY",))["NVIDIA_API_KEY"]
        self.model = model
        self.max_tokens = max_tokens
        self._extra_body = extra_body or {}
        # NVIDIA can report a served checkpoint name that differs from the catalog ID.
        self._reported_models = {model, *reported_models}

    def options(self):
        return {"provider": PROVIDER, "models": [self.model] if self._key else []}

    def predict(self, client, model, prompt, png):
        if model != self.model or not self._key:
            raise ProviderError(f"Configure NVIDIA_API_KEY for the {self.model} endpoint.", stop=True)
        try:
            response = client.post(
                URL,
                headers={"Authorization": f"Bearer {self._key}", "Accept": "application/json"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64encode(png).decode("ascii")}},
                    ] if png is not None else [{"type": "text", "text": prompt}]}],  # text-only condition
                    "max_tokens": self.max_tokens,
                    # This endpoint documents direct answers when reasoning_effort is omitted.
                    "stream": False,
                    **self._extra_body,
                },
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            message = {
                401: "NVIDIA Build rejected the API key (HTTP 401). Check NVIDIA_API_KEY.",
                402: "NVIDIA Build reports insufficient credits (HTTP 402). Check your free trial allowance.",
                403: "This NVIDIA Build account cannot access the endpoint (HTTP 403).",
                404: "The NVIDIA Build model endpoint is unavailable (HTTP 404).",
                429: "NVIDIA Build rate limit reached (HTTP 429). Check the trial quota before another run.",
            }.get(status, f"NVIDIA Build rejected the request (HTTP {status}).")
            if status in (400, 413, 422):
                message = validation_message(error.response)
            raise ProviderError(message, stop=True) from None
        except httpx.RequestError:
            raise ProviderError("Could not reach NVIDIA Build or the request timed out.", stop=True) from None
        try:
            payload = response.json()
            choice = payload["choices"][0]
            finish = choice["finish_reason"]
            raw = choice["message"].get("content")
            model_id = payload.get("model")
            if raw is None and finish == "length":
                raw = ""
            if finish not in ("stop", "length") or not isinstance(raw, str) or (finish == "stop" and not raw.strip()):
                raise ValueError
            if model_id is not None and model_id not in self._reported_models:
                raise ValueError
            usage = payload.get("usage") or {}
            tokens = {name: usage[name] for name in ("prompt_tokens", "completion_tokens", "total_tokens")
                      if type(usage.get(name)) is int}
        except (ValueError, TypeError, IndexError, KeyError, AttributeError):
            raise ProviderError("NVIDIA Build returned an unexpected model ID or unusable reply.", stop=True) from None
        return {
            "prediction": raw.strip(), "rawResponse": raw, "providerModel": model_id,
            "providerResponseId": payload.get("id"), "usage": tokens,
            "providerStatus": "incomplete" if finish == "length" else "completed",
            "finishReason": "max_output_tokens" if finish == "length" else "stop",
        }
