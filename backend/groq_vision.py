"""Evaluate Groq's hosted Qwen vision model on the frozen benchmark."""
import argparse
from base64 import b64encode

import httpx

from .evaluation import ProviderError
from .hosted_benchmark import run_frozen_hosted
from .settings import read_settings

MODEL = "qwen/qwen3.8-27b"
PROVIDER = "Groq"
URL = "https://api.groq.com/openai/v1/chat/completions"
SETTINGS = {
    "maxOutputTokens": 128,
    "responseInstruction": "Answer with one word, Yes or No.",
    "reasoningEffort": "none",
}


class GroqVision:
    endpoint_name = "chat/completions"

    def __init__(self, key):
        self._key = key

    def predict(self, client, model, prompt, png):
        if model != MODEL:
            raise ProviderError("This adapter only runs Groq's Qwen 3.8 27B vision model.", stop=True)
        try:
            response = client.post(
                URL,
                headers={"Authorization": f"Bearer {self._key}"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64encode(png).decode("ascii")}},
                    ]}],
                    "max_completion_tokens": SETTINGS["maxOutputTokens"],
                    "reasoning_effort": SETTINGS["reasoningEffort"],
                    "stream": False,
                },
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            message = (
                "Groq rate limit reached (HTTP 429). Check your organization's limits."
                if status == 429 else f"Groq rejected the request (HTTP {status})."
            )
            raise ProviderError(message, stop=True) from None
        except httpx.RequestError:
            raise ProviderError("Could not reach Groq or the request timed out.", stop=True) from None

        try:
            payload = response.json()
            choice = payload["choices"][0]
            finish = choice["finish_reason"]
            raw = choice["message"].get("content")
            if raw is None and finish == "length":
                raw = ""
            if payload.get("model") != MODEL or finish not in ("stop", "length") or not isinstance(raw, str):
                raise ValueError
            if finish == "stop" and not raw.strip():
                raise ValueError
            usage = payload.get("usage") or {}
            tokens = {
                key: usage[key]
                for key in ("prompt_tokens", "completion_tokens", "total_tokens")
                if type(usage.get(key)) is int
            }
        except (ValueError, TypeError, IndexError, KeyError, AttributeError):
            raise ProviderError("Groq returned an unexpected model ID or unusable reply.", stop=True) from None
        return dict(prediction=raw.strip(), rawResponse=raw, providerModel=payload["model"],
                    providerResponseId=payload.get("id"), providerStatus="completed" if finish=="stop" else "incomplete",
                    finishReason="stop" if finish=="stop" else "max_output_tokens", usage=tokens)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-free-plan", action="store_true",
                        help="Launch using a key from an organization confirmed to be on Groq's Free plan")
    parser.add_argument("--resume", action="store_true", help="Continue only unattempted items after interruption")
    args = parser.parse_args()
    if args.resume and not args.run_free_plan:
        parser.error("--resume requires --run-free-plan")
    credential = "GROQ_API_KEY"
    key = read_settings((credential,))[credential]
    run_frozen_hosted(model=MODEL, provider=PROVIDER, api=GroqVision(key) if key else None,
                      settings=SETTINGS, study="groq-qwen-dec2026", credential=credential,
                      launch=args.run_free_plan, pause_seconds=22, resume=args.resume)


if __name__ == "__main__":
    main()
