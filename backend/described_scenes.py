"""Cloudflare FLUX scene generation and a separate human review."""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import time
from uuid import uuid4

import httpx
from PIL import Image, ImageDraw
from .image_input import decode_image_png
from .settings import read_settings

SCENE_MODE = "described-scene"
SCENE_MODEL = "@cf/black-forest-labs/flux-1-schnell"
SCENE_STEPS = 4
REVIEW_REQUIRED = "Confirm a question and reference answer from the image before evaluation."
CLOUDFLARE_CONFIG = Path(__file__).with_name(".env.local")
CLOUDFLARE_SETTINGS = ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN")


class SceneError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class CloudflareScenes:
    def __init__(self, transport=None, *, config_path=None):
        self._transport = transport
        self._config_path = config_path

    def _credentials(self):
        try:
            settings = read_settings(CLOUDFLARE_SETTINGS, self._config_path)
        except (OSError, UnicodeError):
            raise SceneError(503, "Could not read backend/.env.local. Check the file encoding and permissions.") from None
        return tuple(settings[name] for name in CLOUDFLARE_SETTINGS)

    def generate(self, prompt):
        account, token = self._credentials()
        if not account or not token:
            raise SceneError(503, "Cloudflare Workers AI is not configured. Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in backend/.env.local, then retry.")
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account):
            raise SceneError(503, "The Cloudflare account ID is invalid. Check the backend configuration.")
        url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{SCENE_MODEL}"
        try:
            with httpx.Client(timeout=httpx.Timeout(75, connect=10), transport=self._transport) as client:
                response = client.post(
                    url, headers={"Authorization": f"Bearer {token}"},
                    json={"prompt": prompt, "steps": SCENE_STEPS},
                )
        except httpx.TimeoutException:
            raise SceneError(504, "Cloudflare timed out while generating the image. Retry when you are ready.") from None
        except httpx.RequestError:
            raise SceneError(502, "Could not reach Cloudflare Workers AI. Retry when you are ready.") from None

        try:
            data = response.json()
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {}
        errors = data.get("errors")
        codes = {str(item.get("code")) for item in errors if isinstance(item, dict)} if isinstance(errors, list) else set()
        if "3036" in codes or response.status_code == 402:
            raise SceneError(429, "Cloudflare's image generation quota is exhausted. Wait for it to reset before retrying.")
        if response.status_code == 429 or "3040" in codes:
            raise SceneError(429, "Cloudflare is rate limited or at capacity. Try again later.")
        if response.status_code in (401, 403):
            raise SceneError(503, "Cloudflare denied the request. Check the backend account ID, token, and Workers AI permissions.")
        if not response.is_success or data.get("success") is False:
            raise SceneError(502, "Cloudflare could not generate the scene. Retry when you are ready.")

        result = data.get("result")
        encoded = result.get("image") if isinstance(result, dict) else None
        return _decode_png(encoded)


def _decode_png(encoded):
    try:
        return decode_image_png(encoded)
    except ValueError:
        raise SceneError(502, "Cloudflare returned a missing or invalid image.") from None


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def generate_described_scene(store, provider, prompt, request_key, *, original=None):
    request_key = f"{SCENE_MODE}:{request_key}"
    configuration = {"mode": SCENE_MODE, "prompt": prompt, "model": SCENE_MODEL, "steps": SCENE_STEPS}
    if original:
        configuration["copiedFromTaskId"] = original["id"]
    request_hash = sha256(json.dumps(configuration, sort_keys=True).encode()).hexdigest()
    experiment_id, task_id = uuid4().hex, uuid4().hex
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute("SELECT request_hash, record FROM experiments WHERE request_key=?", (request_key,)).fetchone()
        if existing:
            if existing["request_hash"] != request_hash:
                raise SceneError(409, "This submission key was already used for a different scene.")
            return json.loads(existing["record"])
        db.execute("DELETE FROM scene_requests WHERE lease_until<=?", (time.time(),))
        claimed = db.execute("INSERT OR IGNORE INTO scene_requests VALUES (?,?,?)",
                             (request_key, experiment_id, time.time() + 300))
        if not claimed.rowcount:
            raise SceneError(409, "This scene is already being generated. Wait for the current request to finish.")

    staged = store.staging / f"{task_id}.png"
    destination = store.images / staged.name
    moved = False
    try:
        try:
            if original:
                png = (store.images / (original["id"] + ".png")).read_bytes()
                if sha256(png).hexdigest() != original["imageSha256"]:
                    raise SceneError(409, "The original image has changed. Reload the scene.")
            else:
                png = provider.generate(prompt)
        except SceneError as error:
            if not original and isinstance(provider, CloudflareScenes):
                store.provider_check("Cloudflare", SCENE_MODEL, False, str(error))
            raise
        if not original and isinstance(provider, CloudflareScenes):
            store.provider_check("Cloudflare", SCENE_MODEL, True)
        staged.write_bytes(png)
        image_url = f"/api/tasks/{task_id}/image"
        common = {
            "family": "object-scenes", "questionType": SCENE_MODE, "mode": SCENE_MODE,
            "seed": "", "difficulty": "medium", "verificationStatus": "needs-review",
            "generatorVersion": SCENE_MODEL, "provider": original.get("provider", "Cloudflare") if original else ("Cloudflare" if isinstance(provider, CloudflareScenes) else "Mock image provider"),
        }
        name = prompt if len(prompt) <= 80 else prompt[:77] + "..."
        record = dict(common, id=experiment_id, name=name, scenePrompt=prompt, taskCount=1,
                      requestedTaskCount=1, origin="generated", evaluationStatus="not-evaluated",
                      createdAt=_utc_now(), taskIds=[task_id], configuration=configuration)
        task = dict(common, id=task_id, experimentId=experiment_id, title="Generated scene",
                    question=original["question"] if original else "", referenceAnswer=original["referenceAnswer"] if original else "", explanation="", diagram={},
                    assumptions="Use only what is visible in the image.", configuration=configuration,
                    taskIndex=0, questionImage=image_url, modelInputImage=image_url,
                    imageSha256=sha256(png).hexdigest())
        with store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            lease = db.execute("DELETE FROM scene_requests WHERE request_key=? AND owner=?",
                               (request_key, experiment_id))
            if not lease.rowcount:
                raise SceneError(409, "The generation request expired. Start a new scene if needed.")
            db.execute("INSERT INTO experiments VALUES (?,?,?,?)",
                       (experiment_id, request_key, request_hash, json.dumps(record)))
            db.execute("INSERT INTO tasks VALUES (?,?,?)", (task_id, experiment_id, json.dumps(task)))
            os.replace(staged, destination)
            moved = True
    except BaseException:
        if moved:
            destination.unlink(missing_ok=True)
        with store.connect() as db:
            db.execute("DELETE FROM scene_requests WHERE request_key=? AND owner=?", (request_key, experiment_id))
        raise
    finally:
        staged.unlink(missing_ok=True)
    return record


COLOURS = frozenset(
    "red orange yellow green blue purple violet pink brown black white grey gray silver gold golden beige maroon "
    "navy teal cyan turquoise magenta tan cream khaki olive lavender indigo".split()
)
NUMBER_WORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                "sixteen seventeen eighteen nineteen twenty").split()
HEDGES = re.compile(
    r"\b(?:maybe|perhaps|possibly|unsure|uncertain|unclear|not (?:sure|certain|clear)|hard to (?:tell|say)"
    r"|can(?:not|['’]t) (?:be )?(?:tell|say|determine|determined|confirm)|impossible to)\b"
)
NEGATED = re.compile(r"\b(?:not|no|never|neither|nor|without|\w+n['’]t)\W+(?:\w+\W+){0,2}$")
ARTICLE = re.compile(r"^(?:a|an|the)\s+")


def _phrase(text):
    """A whole-word pattern for a phrase, so "male" never matches inside "female"."""
    words = re.findall(r"[\w'’]+", text)
    return re.compile(r"(?<![\w-])" + r"\W+".join(map(re.escape, words)) + r"(?![\w-])") if words else None


def _options(question):
    """The two answers an "A or B?" question offers, e.g. male and female."""
    match = re.search(r"([\w'’ -]+?)\s+or\s+([\w'’ -]+?)\W*$", question)
    if not match:
        return []
    after = ARTICLE.sub("", match.group(2).strip())
    before = match.group(1).split()[-len(after.split()):]
    return [ARTICLE.sub("", " ".join(before)), after]


# Words that give the same answer. The broad answer accepts the narrower words ("female" accepts "girl"),
# not the other way round: a reviewer who wrote "woman" did not mean "girl".
SAME_ANSWER = {
    "female": ("woman", "women", "girl", "girls", "lady", "ladies"),
    "male": ("man", "men", "boy", "boys", "gentleman", "gentlemen", "guy", "guys"),
    "woman": ("female", "lady"),
    "women": ("females", "ladies"),
    "man": ("male", "gentleman", "guy"),
    "men": ("males", "gentlemen", "guys"),
    "grey": ("gray",), "gray": ("grey",),
    "gold": ("golden",), "golden": ("gold",),
}
# Answers that contradict each other even when the question does not list them ("What is the gender?").
OPPOSITE = {"female": "male", "male": "female", "woman": "man", "man": "woman", "women": "men", "men": "women",
            "girl": "boy", "boy": "girl", "girls": "boys", "boys": "girls", "lady": "gentleman", "gentleman": "lady"}


def _forms(answer):
    """Every way of writing an answer: its synonyms and, for a count, the digit or the word."""
    forms = [answer, *SAME_ANSWER.get(answer, ())]
    if answer.isdigit() and int(answer) < len(NUMBER_WORDS):
        forms.append(NUMBER_WORDS[int(answer)])
    elif answer in NUMBER_WORDS:
        forms.append(str(NUMBER_WORDS.index(answer)))
    return forms


def _competitors(question, reference):
    """Answers that would contradict the reference: the other option, another colour, another count, the opposite."""
    own = set(_forms(reference))
    if " or " in question:
        rivals = [option for option in _options(question) if option and option != reference and option not in reference.split()]
    elif re.search(r"\bcolou?rs?\b", question):
        rivals = sorted(COLOURS - set(reference.split()))
    elif reference.isdigit() or reference in NUMBER_WORDS:
        value = reference if reference.isdigit() else str(NUMBER_WORDS.index(reference))
        rivals = [str(n) for n in range(100) if str(n) != value]
        rivals += [word for index, word in enumerate(NUMBER_WORDS) if str(index) != value]
    else:
        rivals = []
    if reference in OPPOSITE:
        rivals.append(OPPOSITE[reference])
    return [form for rival in rivals for form in _forms(rival) if form not in own]


def scene_reply_commits_to(question, reference, reply):
    """True when a descriptive reply gives the reviewed answer and nothing that competes with it.

    "They appear to be female, with long hair" answers "female"; "male or female", "not female", "maybe female"
    and "female ... or male" do not. Synonyms count ("a woman" answers "female"). A colour question also refuses a
    second colour, a count question a second number, and a name question a name given for someone else.
    """
    question = " ".join(question.casefold().split()).rstrip(" ?.!")
    reference = ARTICLE.sub("", " ".join(reference.casefold().split()).rstrip("."))
    pattern = _phrase(reference) and re.compile("|".join(_phrase(form).pattern for form in _forms(reference)))
    hits = list(pattern.finditer(reply)) if pattern else []
    if not hits or HEDGES.search(reply):
        return False
    for hit in hits:
        before, after = reply[:hit.start()], reply[hit.end():]
        if NEGATED.search(before) or re.search(r"\bor\W+(?:\w+\W+){0,3}$", before) or re.match(r"\W+(?:\w+\W+){0,2}or\b", after):
            return False
    rest = pattern.sub(" ", reply)
    if any(_phrase(other).search(rest) for other in _competitors(question, reference) if _phrase(other)):
        return False
    role = re.fullmatch(r"what is (?:the )?name of (?:the )?([\w-]+)", question)
    if role:
        named = re.findall(r"\bname of (?:the )?([\w-]+)|\b([\w-]+)['’]s name\b", reply)
        if any((a or b) != role.group(1) for a, b in named):
            return False
    return True


def scene_color_subject(question):
    match = re.fullmatch(r"what colou?r is (?:the |a |an )?(.+?)[?.!]*", question.strip(), re.I)
    return match.group(1).strip() if match else None


def proof_caption(question, answer, subject):
    color_subject = scene_color_subject(question)
    if color_subject:
        subject = (subject or color_subject).lower()
        trait = "Its fur" if subject.casefold() in {"cat", "dog", "kitten", "puppy", "rabbit", "bear"} else "Its colour"
        return f"Here is the {subject}. {trait} is {answer.rstrip('.').lower()}."
    return f"Here is the {subject}. Confirmed answer: {answer}." if subject else f"Confirmed answer: {answer}."


def scene_proof(store, task):
    image = (store.images / (task["id"] + ".png")).read_bytes()
    if sha256(image).hexdigest() != task["imageSha256"]:
        raise SceneError(409, "The saved scene image has changed.")
    oval = task.get("annotation")
    if not oval or task["verificationStatus"] != "human-verified":
        return image
    with Image.open(BytesIO(image)) as proof:
        w, h = proof.size
        bounds = [(oval["left"]*(w-1), oval["top"]*(h-1)), (oval["right"]*(w-1), oval["bottom"]*(h-1))]
        ImageDraw.Draw(proof).ellipse(bounds, outline="#16824a", width=max(2, round(min(w,h)/200)))
        output = BytesIO()
        proof.save(output, format="PNG")
        return output.getvalue()


def review_described_scene(store, experiment_id, question, reference_answer, annotation, subject):
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT record FROM experiments WHERE id=?", (experiment_id,)).fetchone()
        record = json.loads(row["record"]) if row else None
        if not record or record.get("mode") != SCENE_MODE:
            raise SceneError(404, "Generated scene not found.")
        row = db.execute("SELECT record FROM tasks WHERE experiment_id=?", (experiment_id,)).fetchone()
        if not row:
            raise SceneError(409, "The scene image is unavailable. Generate a new scene to review it.")
        task = json.loads(row["record"])
        if record["verificationStatus"] == "human-verified":
            if (task["question"], task["referenceAnswer"], task.get("annotation"), task.get("subject", "")) == (question, reference_answer, annotation, subject):
                return {"experiment": record, "tasks": [task]}
            raise SceneError(409, "This review is already confirmed. Generate another scene for a fresh review.")
        try:
            image = (store.images / f"{task['id']}.png").read_bytes()
            if sha256(image).hexdigest() != task["imageSha256"]:
                raise OSError
        except OSError:
            raise SceneError(409, "The saved scene image is unavailable or has changed. Generate a new scene to review it.") from None
        record.update(verificationStatus="human-verified", reviewedAt=_utc_now())
        task.update(annotation=annotation, subject=subject, reviewedImageSha256=task["imageSha256"],
                    explanationImage=f"/api/tasks/{task['id']}/explanation",
                    explanation=proof_caption(question, reference_answer, subject), question=question, referenceAnswer=reference_answer, answer=reference_answer,
                    verificationStatus="human-verified", reviewedAt=record["reviewedAt"])
        db.execute("UPDATE experiments SET record=? WHERE id=?", (json.dumps(record), experiment_id))
        db.execute("UPDATE tasks SET record=? WHERE id=?", (json.dumps(task), task["id"]))
        return {"experiment": record, "tasks": [task]}

