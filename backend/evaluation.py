"""Run visual model evaluations and score responses locally."""
from copy import copy
from base64 import b64encode
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
import time
from uuid import uuid4

import httpx
from .described_scenes import SCENE_MODE, scene_color_subject, scene_reply_commits_to

from .families.monthly_sales import QUESTIONS as SALES_QUESTIONS
from .settings import read_settings
from .comparison import CONTROLLED_MODE, run_metrics
from .families.networks import misconception_answers
from .text_inputs import PREAMBLE, TEXT_ONLY, describe

OPENROUTER_URL = "https://openrouter.ai/api/v1/responses"
SCORING_VERSION = "answer-v1"
MAX_OUTPUT_TOKENS = 1024
IMAGE_DETAIL = "auto"
NUMERIC_TYPES = {
    "shortest-route", "ecg-count", "first-overload", "minimum-cut", "threshold", "candlestick", "counting",
    "bar-difference", "cell-lookup", "schedule-free", "branch-count", "grid-area",
}


class ProviderError(Exception):
    def __init__(self, message, *, stop=False):
        super().__init__(message)
        self.stop = stop


class LocalVision:
    binary_instruction = "Answer with one word, Yes or No."
    model = "local/SmolVLM-500M-Instruct-Q8_0"
    name = "Local llama.cpp"
    model_ids = (model, "local/Qwen3VL-2B-Instruct-Q4_K_M")
    ports = (8340, 8341)

    def __init__(self):
        self._endpoints = None

    @classmethod
    def enabled(cls):
        return read_settings(("EKAYANTRA_LOCAL_VISION",))["EKAYANTRA_LOCAL_VISION"] == "1"

    @classmethod
    def active_models(cls):
        endpoints = {}
        with httpx.Client(trust_env=False, timeout=1) as client:
            for port in cls.ports:
                base_url = f"http://127.0.0.1:{port}/v1"
                try:
                    response = client.get(f"{base_url}/models")
                    response.raise_for_status()
                    model = response.json()["data"][0]["id"]
                    if model in cls.model_ids:
                        endpoints.setdefault(model, base_url)
                except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
                    continue
        return endpoints

    def options(self):
        if self._endpoints is None:
            self._endpoints = self.active_models()
        return {"provider": self.name, "models": list(self._endpoints)}

    def predict(self, client, model, prompt, png):
        if model not in self.options()["models"]:
            raise ProviderError("Start the selected local vision model and refresh the model list.", stop=True)
        content = [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64encode(png).decode("ascii")}},
            {"type": "text", "text": prompt},
        ] if png is not None else [{"type": "text", "text": prompt}]  # text-only condition: no image at all
        try:
            reply = client.post(f"{self._endpoints[model]}/chat/completions", json={
                "model": model, "messages": [{"role": "user", "content": content}],
                "temperature": 0, "max_tokens": 128, "stream": False,
            }, timeout=120)
            reply.raise_for_status()
            data = reply.json()
            choice = data["choices"][0]
            answer = choice["message"]["content"]
            if not isinstance(answer, str) or data.get("model") != model:
                raise ValueError
            reason = choice["finish_reason"]
            if reason not in ("length", "stop"):
                raise ValueError
        except httpx.TimeoutException:
            raise ProviderError("Local inference timed out. Check CPU and memory before restarting the run.", stop=True) from None
        except httpx.HTTPError:
            raise ProviderError("Local inference is unavailable. Start the selected EkaYantra local vision server.", stop=True) from None
        except (IndexError, ValueError, KeyError, TypeError):
            raise ProviderError("The local server returned an unexpected answer or model ID.", stop=True) from None
        usage = data.get("usage") or {}
        return {"prediction": answer.strip(), "rawResponse": answer, "providerModel": model,
                "providerResponseId": data.get("id"), "providerStatus": "incomplete" if reason == "length" else "completed",
                "finishReason": "max_output_tokens" if reason == "length" else reason,
                "usage": {key: value for key, value in usage.items() if type(value) is int}}


class OpenRouter:
    reasoning_effort = None
    max_output_tokens = MAX_OUTPUT_TOKENS

    def __init__(self):
        config = read_settings(("OPENROUTER_API_KEYS", "OPENROUTER_API_KEY", "EKAYANTRA_FREE_ONLY", "EKAYANTRA_VISION_MODELS"))
        keys = config["OPENROUTER_API_KEYS"] or config["OPENROUTER_API_KEY"]
        self._keys = list(dict.fromkeys(key.strip() for key in keys.split(",") if key.strip()))
        self._unavailable = set()
        self.free_only = config["EKAYANTRA_FREE_ONLY"] == "1"
        models = config["EKAYANTRA_VISION_MODELS"].split(",")
        self.models = list(dict.fromkeys(model.strip() for model in models if model.strip()))
        if self.free_only:
            self.models = [model for model in self.models if model.endswith(":free")]

    def options(self):
        return {"provider": "OpenRouter", "models": self.models if self._keys else []}

    def request_settings(self):
        return {"maxOutputTokens": self.max_output_tokens, "imageDetail": IMAGE_DETAIL, "store": False, "freeOnly": self.free_only}

    def predict(self, client, model, prompt, png):
        routing = {}
        if self.free_only:
            if model not in self.models:
                raise ProviderError("Select an explicitly free model on the backend allowlist.", stop=True)
            routing = {"provider": {"max_price": {"prompt": 0, "completion": 0, "image": 0, "request": 0}}}
        key_index = next((index for index in range(len(self._keys)) if index not in self._unavailable), None)
        if key_index is None:
            raise ProviderError("No OpenRouter key is available. Update the backend credentials.", stop=True)
        try:
            response = client.post(
                OPENROUTER_URL,
                headers={"Authorization": f"Bearer {self._keys[key_index]}"},
                json={
                    "model": model,
                    "max_output_tokens": self.max_output_tokens,
                    **({"reasoning": {"effort": self.reasoning_effort}} if self.reasoning_effort else {}),
                    "stream": False,
                    "store": False,
                    "input": [{
                        "role": "user",
                        "content": [
                            {"type": "input_text", "text": prompt},
                            {"type": "input_image",
                             "image_url": "data:image/png;base64," + b64encode(png).decode("ascii"),
                             "detail": IMAGE_DETAIL},
                        ],
                    }],
                    **routing,
                },
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            if code == 401 or (code == 402 and _key_limit_reached(error.response)):
                self._unavailable.add(key_index)
                has_standby = len(self._unavailable) < len(self._keys)
                message = f"OpenRouter rejected the active key (HTTP {code})."
                if has_standby:
                    message += " The next task will use a standby key."
                raise ProviderError(message, stop=not has_standby) from None
            if code == 429:
                raise ProviderError("OpenRouter rate limit reached (HTTP 429). Start another run when the limit resets.", stop=True) from None
            if code == 402:
                raise ProviderError("OpenRouter quota is exhausted (HTTP 402). Check the free allowance.", stop=True) from None
            if code in (400, 404, 422):
                raise ProviderError(f"OpenRouter rejected the model or image input (HTTP {code}). Check the exact vision model ID and available routes.", stop=True) from None
            if code == 403:
                raise ProviderError("OpenRouter denied access (HTTP 403). Check key permissions and model access.", stop=True) from None
            raise ProviderError(f"OpenRouter returned HTTP {code}. Check provider availability before another run.", stop=code < 500) from None
        except httpx.TimeoutException:
            raise ProviderError("OpenRouter timed out. Check provider availability before another run.", stop=True) from None
        except httpx.RequestError:
            raise ProviderError("Could not reach OpenRouter or the request timed out.", stop=True) from None

        try:
            data = response.json()
            status = data["status"]
            if not isinstance(status, str):
                raise TypeError
            if data.get("error") or status not in ("completed", "incomplete"):
                raise ProviderError("OpenRouter did not complete the response.", stop=True)
            content = _read_response_text(data)
            if status == "completed" and not content.strip():
                raise ProviderError("OpenRouter returned a malformed response with no answer text.", stop=True)
        except (ValueError, KeyError, TypeError):
            raise ProviderError("OpenRouter returned an unexpected response.", stop=True) from None
        usage = data.get("usage")
        if not isinstance(usage, dict):
            usage = {}
        counters = {
            "prompt_tokens": usage.get("input_tokens", usage.get("prompt_tokens")),
            "completion_tokens": usage.get("output_tokens", usage.get("completion_tokens")),
            "total_tokens": usage.get("total_tokens"),
            "cost": usage.get("cost"),
        }
        details = data.get("incomplete_details")
        reason = details.get("reason") if isinstance(details, dict) else None
        return {
            "prediction": content.strip(),
            "rawResponse": content,
            "providerModel": data.get("model"),
            "providerResponseId": data.get("id"),
            "providerStatus": status,
            "finishReason": (reason or "incomplete") if status == "incomplete" else "stop",
            "usage": {key: value for key, value in counters.items() if type(value) in (int, float)},
        }


def _key_limit_reached(response):
    try:
        metadata = response.json()["error"]["metadata"]
        return metadata.get("limit_source") == "openrouter_key_limit"
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def _read_response_text(data):
    output = data.get("output", [])
    if not isinstance(output, list):
        raise TypeError
    messages = []
    for item in output:
        if item["type"] != "message" or item.get("role") != "assistant":
            continue
        parts = [part["text"] for part in item["content"] if part["type"] == "output_text"]
        if parts:
            messages.append("".join(parts))
    if messages:
        return "\n".join(messages)
    text = data.get("output_text", "")
    if not isinstance(text, str):
        raise TypeError
    return text


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def new_evaluation(experiment, model, provider="OpenRouter", request_settings=None):
    return {
        "id": uuid4().hex,
        "experimentId": experiment["id"],
        "model": model,
        "provider": provider,
        "providerApi": "responses" if provider == "OpenRouter" else ("chat/completions" if provider == LocalVision.name else "mock"),
        "scoringVersion": SCORING_VERSION,
        "requestSettings": request_settings,
        "createdAt": _utc_now(),
        "taskCount": experiment["taskCount"],
        "results": [],
        "summary": {name: 0 for name in ("correct", "incorrect", "unscorable", "error")},
    }


# Revision 2 of a question type means its answer-format instruction changed; replies from an older revision are not comparable.
FORMAT_REVISIONS = {"occlusion": 2, "relative-position": 2}


def format_revision(kind):
    return FORMAT_REVISIONS.get(kind, 1)


def answer_instruction(task):
    kind = task["questionType"]
    if kind in ("occlusion", "relative-position"):
        # Several objects in a scene can share a color, so the answer must name color and shape.
        return "Reply with the object's color and shape, for example Red Triangle."
    if kind in ("reachability", "failover-route", "grid-path", "water-threshold", "cold-duration", "access-route"):
        return "Reply with Yes or No only."
    if kind == "disconnecting-link":
        return "Reply with the two device labels separated by a dash."
    if kind in NUMERIC_TYPES:
        return "Reply with a single number."
    if kind == "trend":
        return "Reply with Higher or Lower only."
    if kind == "comparison":
        return "Reply with Alpha or Beta only."
    if kind == SCENE_MODE:
        return "Reply with only a short answer to the question."
    return "Reply with only the answer label or word."


def normalize_answer(kind, value, *, reference=False):
    value = " ".join(value.strip().casefold().split()).rstrip(".")
    if kind in ("reachability", "failover-route", "grid-path", "water-threshold", "cold-duration", "access-route"):
        return value if value in ("yes", "no") else None
    if kind == "disconnecting-link":
        labels = re.split(r"\s*[-–—]\s*", value)
        return " – ".join(sorted(labels)) if len(labels) == 2 and all(labels) else None
    if kind == "shortest-route":
        if reference:
            value = value.split("(", 1)[0].strip()
        value = value.removesuffix("ms").strip()
    if kind in NUMERIC_TYPES:
        return str(int(value)) if re.fullmatch(r"[+-]?\d{1,12}", value) else None
    if kind == "comparison":
        # References say "Series Alpha" while the instruction asks for "Alpha or Beta only".
        value = value.removeprefix("series ").strip()
    return value or None


def normalize_scene_reply(question, answer):
    # Only unwrap a statement that restates the question's own subject.
    name_query = re.fullmatch(r"what is (?:the )?(name of .+)", " ".join(question.casefold().split()).rstrip(" ?"))
    if name_query:
        role = re.fullmatch(r"name of (?:the )?([\w-]+)", name_query.group(1))
        subject_pattern = re.escape(name_query.group(1))
        if role:
            subject_pattern = rf"(?:{subject_pattern}|{re.escape(role.group(1))}['’]s name)"
        name_statement = re.fullmatch(
            rf"(?:based on the (?:provided certificate|certificate(?: provided)?),\s*)?"
            rf"(?:the )?{subject_pattern}(?: on the certificate)?(?:\s+is\s+|\s*:\s*)(.+)", answer,
        )
        if name_statement:
            answer = name_statement.group(1)
    subject = scene_color_subject(question)
    if subject:
        color_statement = re.fullmatch(
            rf"(?:the )?{re.escape(subject.casefold())}(?:['’]s (?:fur|colou?r))? is (.+)", answer,
        )
        if color_statement:
            answer = color_statement.group(1)
    formatting = re.fullmatch(r"(\*\*|__|`)(.+)\1", answer)
    return formatting.group(2).strip().rstrip(".").rstrip() if formatting else answer


def score_answer(task, prediction):
    kind = task["questionType"]
    expected = normalize_answer(kind, task["referenceAnswer"], reference=True)
    answer = normalize_answer(kind, prediction)
    if task.get("configuration", {}).get("mode") == CONTROLLED_MODE and answer is None:
        match = re.match(r"^\s*(?:\*\*|__)?(yes|no)(?:\*\*|__)?(?=\s*[,.:;!—–-]|\s*$)", prediction, re.I)
        opposite = match and ("no" if match.group(1).lower() == "yes" else "yes")
        # A leading answer counts only if the reply never gives the other one as an answer of its own:
        # "Yes. Actually, No." commits to neither, while "Yes, there is no break" still answers Yes.
        if match and not re.search(rf"\b{opposite}\b(?:\*\*|__)?(?=\s*[.,;:!?)]|\s*$)", prediction[match.end():], re.I):
            answer = match.group(1).lower()
    if kind == SCENE_MODE and answer:
        answer = normalize_scene_reply(task["question"], answer) or None
    if kind in SALES_QUESTIONS and answer:
        matches = []
        for row in task["diagram"]["rows"]:
            month, year = row["period"].lower().split()
            if answer in (month, month[:3], f"{month[:3]} {year}", row["period"].lower()):
                matches.append(row["period"].lower())
        if len(matches) > 1:
            return "unscorable", None, []
        if matches:
            answer = matches[0]
    if kind != SCENE_MODE and answer is not None and expected is not None and len(answer.split()) > len(expected.split()) + 1:
        # A label question asks for a bare label. A sentence or paragraph is a format failure, not a wrong answer,
        # whether or not it mentions the right label, so every model is held to the same rule.
        return "unscorable", None, []
    if expected is None or answer is None:
        return "unscorable", answer, []
    if answer == expected:
        return "correct", answer, []
    if kind == SCENE_MODE and scene_reply_commits_to(task["question"], task["referenceAnswer"], answer):
        # A reviewed scene question has no fixed label list, so a descriptive reply that reaches the reviewed
        # answer, and offers nothing competing with it, is correct ("They appear to be female" for "female").
        return "correct", expected, []
    diagnostics = task.get("misconceptionAnswers")
    if diagnostics is None:
        diagnostics = misconception_answers(task["diagram"]) if task["family"] == "network-diagrams" else []
    matches = [item["label"] for item in diagnostics if normalize_answer(kind, item["answer"]) == answer]
    return "incorrect", answer, matches


def read_question_png(store, task):
    png = (store.images / f"{task['id']}.png").read_bytes()
    if sha256(png).hexdigest() != task.get("imageSha256"):
        raise OSError("Question PNG checksum mismatch")
    return png


def run_evaluation(store, provider, run, *, pause_seconds=0, max_new_tasks=None, request_timeout=75):
    if isinstance(provider, OpenRouter):
        provider = copy(provider)
        provider.reasoning_effort = (run.get("requestSettings") or {}).get("reasoningEffort")
        provider.max_output_tokens = (run.get("requestSettings") or {}).get("maxOutputTokens", MAX_OUTPUT_TOKENS)
    tasks = store.tasks(run["experimentId"])
    attempted = {result["taskId"] for result in run["results"]}
    pending = [task for task in tasks if task["id"] not in attempted]
    run["metrics"] = run_metrics(tasks, run["results"])
    if not store.save_evaluation(run, "running"):
        return
    with httpx.Client(timeout=httpx.Timeout(request_timeout, connect=10), trust_env=not isinstance(provider, LocalVision)) as client:
        for index, task in enumerate(pending[:max_new_tasks]):
            if index and pause_seconds:
                time.sleep(pause_seconds)
            if not store.save_evaluation(run, "running"):
                return
            start = time.monotonic()
            stop = False
            text_only = (run.get("requestSettings") or {}).get("inputMode") == TEXT_ONLY
            facts = describe(task) if text_only else None
            result = {"taskId": task["id"], "expectedAnswer": task["referenceAnswer"], "question": task["question"],
                      "imageSha256": None if text_only else task.get("imageSha256")}
            try:
                png = None if text_only else read_question_png(store, task)
                if text_only and facts is None:
                    raise OSError("This family has no text form.")
            except OSError as problem:
                message = str(problem) if text_only else "The saved question PNG is missing or its checksum does not match."
                result.update(status="error", error=message)
            else:
                prompt = task["question"]
                if task["questionType"] != SCENE_MODE and "inputFingerprint" not in run:
                    prompt = "\n\n".join((prompt, task["assumptions"], answer_instruction(task)))
                if text_only:
                    prompt = PREAMBLE + facts + "\n\n" + prompt
                instruction = (run.get("requestSettings") or {}).get("responseInstruction")
                if instruction:
                    prompt = prompt + "\n\n" + instruction
                result["modelInputPrompt"] = prompt
                if run.get("trackInFlight"):
                    run["inFlight"] = result
                    if not store.save_evaluation(run, "running"):
                        return
                try:
                    response = provider.predict(client, run["model"], prompt, png)
                    if run["provider"] in ("OpenRouter", LocalVision.name, "NVIDIA Build"):
                        store.provider_check(run["provider"], run["model"], True)
                    status, answer, matches = score_answer(task, response["prediction"])
                    if response["providerStatus"] == "incomplete":
                        status, answer, matches = "unscorable", None, []
                        if ((run.get("requestSettings") or {}).get("stopOnEmptyLimit")
                                and response["finishReason"] == "max_output_tokens"
                                and not response["prediction"].strip() and index + 1 < len(pending)):
                            stop = True
                            run["stopReason"] = "empty-output-limit"
                    result.update(response, status=status, parsedAnswer=answer, matchedMisconceptions=matches)
                except ProviderError as error:
                    if run["provider"] in ("OpenRouter", LocalVision.name, "NVIDIA Build"):
                        store.provider_check(run["provider"], run["model"], False, str(error))
                    stop = error.stop
                    result.update(status="error", error=str(error))
            result["latencyMs"] = round((time.monotonic() - start) * 1000)
            run.pop("inFlight", None)
            run["results"].append(result)
            run["summary"][result["status"]] += 1
            run["metrics"] = run_metrics(tasks, run["results"])
            if not store.save_evaluation(run, "running"):
                return
            if stop:
                break
    run["finishedAt"] = _utc_now()
    errors = run["summary"]["error"]
    status = "completed"
    if errors or len(run["results"]) != run["taskCount"]:
        status = "partial" if len(run["results"]) > errors else "failed"
    store.save_evaluation(run, status)

