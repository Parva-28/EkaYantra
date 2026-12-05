"""Run the existing frozen comparison through Google's free-only Gemma endpoint."""
import argparse
from base64 import b64encode

import httpx

from .evaluation import ProviderError
from .hosted_benchmark import run_frozen_hosted
from .settings import read_settings

MODEL = "gemma-4-31b-it"
PROVIDER = "Google AI Studio"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
SETTINGS = {
    "maxOutputTokens": 8192,
    "responseInstruction": "Answer with one word, Yes or No.",
    "freeOnly": True,
}


class GoogleGemma:
    endpoint_name = "generateContent"

    def __init__(self, api_key):
        self._api_key = api_key

    def predict(self, client, model, prompt, png):
        if model != MODEL:
            raise ProviderError("Select the free-only Gemma 4 31B model.", stop=True)
        try:
            response = client.post(
                URL,
                headers={"x-goog-api-key": self._api_key},
                json={
                    "contents": [{"role": "user", "parts": [
                        {"inlineData": {"mimeType": "image/png", "data": b64encode(png).decode("ascii")}},
                        {"text": prompt},
                    ]}],
                    "generationConfig": {"maxOutputTokens": SETTINGS["maxOutputTokens"]},
                },
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            detail = {
                400: "Google AI Studio rejected the image or request settings (HTTP 400).",
                401: "Google AI Studio rejected the API key (HTTP 401).",
                403: "This Google AI Studio project cannot access Gemma (HTTP 403).",
                404: "Gemma 4 31B is unavailable on this Google AI Studio project (HTTP 404).",
                429: "Google AI Studio quota or rate limit reached (HTTP 429). Check the project's active quota.",
            }.get(status, f"Google AI Studio returned HTTP {status}.")
            if status == 403:
                try:
                    error = error.response.json().get("error")
                    message = str(error.get("message", "")).lower() if isinstance(error, dict) else ""
                except (ValueError, AttributeError):
                    message = ""
                if "free tier is not available for this project" in message:
                    detail = "Google has disabled free Gemini API access for this project (HTTP 403)."
            raise ProviderError(detail, stop=True) from None
        except httpx.RequestError:
            raise ProviderError("Could not reach Google AI Studio or the request timed out.", stop=True) from None

        try:
            data = response.json()
            candidate = data["candidates"][0]
            finish = candidate["finishReason"]
            parts = candidate.get("content", {}).get("parts", [])
            raw = "".join(part.get("text", "") for part in parts if not part.get("thought"))
            if finish not in ("STOP", "MAX_TOKENS") or (finish=="STOP" and not raw.strip()):
                raise ValueError
            usage = data.get("usageMetadata", {})
            counters = {
                key: usage[field] for key, field in (
                    ("prompt_tokens", "promptTokenCount"),
                    ("completion_tokens", "candidatesTokenCount"),
                    ("total_tokens", "totalTokenCount"),
                ) if type(usage.get(field)) is int
            }
        except (ValueError, TypeError, IndexError, KeyError, AttributeError):
            raise ProviderError("Google AI Studio returned no usable model reply.", stop=True) from None
        return dict(prediction=raw.strip(), rawResponse=raw,
                    providerModel=data.get("modelVersion"), providerResponseId=data.get("responseId"),
                    providerStatus="completed" if finish=="STOP" else "incomplete",
                    finishReason="stop" if finish=="STOP" else "max_output_tokens", usage=counters)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="Execute the 16 planned zero-cost requests")
    args = parser.parse_args()
    credential = "GOOGLE_AI_STUDIO_API_KEY"
    key = read_settings((credential,))[credential]
    run_frozen_hosted(model=MODEL, provider=PROVIDER, api=GoogleGemma(key) if key else None,
                      settings=SETTINGS, study="direct-gemma-dec2026", credential=credential,
                      launch=args.run, pause_seconds=15)


if __name__ == "__main__":
    main()
