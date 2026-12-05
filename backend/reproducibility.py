"""Regenerate a frozen controlled benchmark from its saved settings and compare it with the saved tasks.

    python -m backend.reproducibility EXPERIMENT_ID [--data-dir PATH]

The saved benchmark, its PNGs and model results are only read. Regeneration happens in scratch storage.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import shutil
import sys
from tempfile import TemporaryDirectory
import threading
from uuid import uuid4

from PIL import Image

from .benchmark import fingerprint
from .comparison import CONTROLLED_MODE, CONTROLLED_VARIANTS
from .service import generate_experiment
from .storage import Store

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_CONFIG = ("family", "mode", "seed", "difficulty", "taskCount")
REQUIRED_TASK = ("setIndex", "variant", "setSeed")
# Model-visible text, the reference, and the stable metadata that defines a task. Storage paths, IDs and timestamps are excluded.
CONTENT_FIELDS = (
    ("question", "Question changed", lambda t: t.get("question")),
    ("assumptions", "Question assumptions changed", lambda t: t.get("assumptions")),
    ("referenceAnswer", "Reference answer changed", lambda t: t.get("referenceAnswer")),
    ("setSeed", "Set seed changed", lambda t: (t.get("comparison") or {}).get("setSeed")),
    ("failureType", "Failure type changed", lambda t: (t.get("comparison") or {}).get("failureType")),
    ("changedLinkId", "Failed link changed", lambda t: (t.get("comparison") or {}).get("changedLinkId")),
    ("graphSha256", "Network graph changed", lambda t: (t.get("answerVerification") or {}).get("graphSha256")),
)
PASSING = ("Matched", "Pixels identical")
_locks = {}
_locks_guard = threading.Lock()


class CheckRunning(RuntimeError):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat()


def _digest(path):
    return sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS reproducibility_checks(
      id TEXT PRIMARY KEY, experiment_id TEXT NOT NULL, created_at TEXT NOT NULL, status TEXT NOT NULL, record TEXT NOT NULL)""")


def latest(store, experiment_id):
    with store.connect() as db:
        initialize(db)
        row = db.execute("SELECT record FROM reproducibility_checks WHERE experiment_id=? ORDER BY created_at DESC LIMIT 1",
                         (experiment_id,)).fetchone()
    return json.loads(row[0]) if row else None


def _save(store, record):
    with store.connect() as db:
        initialize(db)
        db.execute("INSERT INTO reproducibility_checks VALUES (?,?,?,?,?)",
                   (record["id"], record["experimentId"], record["finishedAt"], record["status"], json.dumps(record)))


def _missing_fields(experiment, tasks):
    missing = [f"configuration.{key}" for key in REQUIRED_CONFIG if key not in (experiment.get("configuration") or {})]
    if not experiment.get("generatorVersion"):
        missing.append("generatorVersion")
    if not experiment.get("inputFingerprint"):
        missing.append("inputFingerprint (benchmark was not frozen)")
    for task in tasks:
        comparison = task.get("comparison") or {}
        for key in REQUIRED_TASK:
            if key not in comparison:
                missing.append(f"task {task['id']}: comparison.{key}")
        if not task.get("imageSha256"):
            missing.append(f"task {task['id']}: imageSha256")
    return missing


def _key(task):
    comparison = task.get("comparison") or {}
    return comparison.get("setIndex"), comparison.get("variant")


def _index(tasks):
    by_key, duplicates = {}, []
    for task in tasks:
        key = _key(task)
        if key in by_key:
            duplicates.append(key)
        by_key[key] = task
    return by_key, duplicates


def manifest_match(experiment, tasks):
    for path in sorted((ROOT / "benchmarks").glob("controlled-network-*.json")):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("configuration") == experiment["configuration"]:
            matched = fingerprint(dict(experiment=experiment, tasks=tasks)) == manifest.get("fingerprint")
            return dict(path=path.relative_to(ROOT).as_posix(), matched=matched)
    return None


def _same_pixels(first, second):
    """True when two PNGs decode to the same picture, whatever the file bytes."""
    if not (first.is_file() and second.is_file()):
        return False
    with Image.open(first) as a, Image.open(second) as b:
        return a.size == b.size and a.convert("RGBA").tobytes() == b.convert("RGBA").tobytes()


def history(store, experiment_id, limit=6):
    """Short summaries of recent checks, newest first, so repeated runs can be compared."""
    with store.connect() as db:
        initialize(db)
        rows = db.execute("SELECT record FROM reproducibility_checks WHERE experiment_id=? ORDER BY created_at DESC LIMIT ?",
                          (experiment_id, limit)).fetchall()
    records = [json.loads(row[0]) for row in rows]
    return [dict(id=r["id"], finishedAt=r["finishedAt"], status=r["status"], counts=r.get("counts", {}),
                 regeneratedInputFingerprint=r.get("regeneratedInputFingerprint")) for r in records]


def regenerated_image(store, experiment_id, check_id, task_id):
    """The PNG a past check regenerated for one saved task, or None. IDs are validated before touching the filesystem."""
    if not all(re.fullmatch(r"[0-9a-f]{32}", value) for value in (check_id, task_id)):
        return None
    with store.connect() as db:
        initialize(db)
        row = db.execute("SELECT 1 FROM reproducibility_checks WHERE id=? AND experiment_id=?", (check_id, experiment_id)).fetchone()
    path = store.root / "reproducibility" / check_id / f"{task_id}.png"
    return path if row and path.is_file() else None


def compare(store, tasks, scratch, regenerated_tasks, keep=None):
    expected, expected_dupes = _index(tasks)
    actual, actual_dupes = _index(regenerated_tasks)
    rows, counts = [], dict(expectedTasks=len(tasks), regeneratedTasks=len(regenerated_tasks), imagesMatched=0,
                            pixelsMatched=0, tasksMatched=0, baselineImagesMatched=0, proofImagesMatched=0)
    rank = {variant: i for i, variant in enumerate(CONTROLLED_VARIANTS)}
    order = lambda k: (k[0] if k[0] is not None else -1, rank.get(k[1], len(rank)), str(k[1]))
    for key in sorted(set(expected) | set(actual), key=order):
        saved, fresh = expected.get(key), actual.get(key)
        row = dict(setIndex=key[0], variant=key[1], taskId=saved["id"] if saved else None, differences=[])
        if saved is None:
            label = "Missing task in the saved benchmark"
            row.update(result=label, regeneratedImageSha256=_digest(scratch.images / f"{fresh['id']}.png"),
                       differences=[dict(field="task", label=label)])
            rows.append(row)
            continue
        if fresh is None:
            label = "Missing task after regeneration"
            row.update(result=label, expectedImageSha256=saved.get("imageSha256"), differences=[dict(field="task", label=label)])
            rows.append(row)
            continue
        frozen = saved.get("imageSha256")
        if keep is not None:
            keep.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(scratch.images / f"{fresh['id']}.png", keep / f"{saved['id']}.png")
        baseline = _digest(store.images / f"{saved['id']}.png")
        regenerated_png = _digest(scratch.images / f"{fresh['id']}.png")
        row.update(expectedImageSha256=frozen, regeneratedImageSha256=regenerated_png, baselineImageSha256=baseline)
        if baseline is None:
            row["differences"].append(dict(field="baselineImage", label="Saved PNG missing", expected=frozen, actual=None))
        elif baseline != frozen:
            row["differences"].append(dict(field="baselineImage", label="Saved PNG altered", expected=frozen, actual=baseline))
        else:
            counts["baselineImagesMatched"] += 1
        encoding_only = False
        if regenerated_png == frozen:
            counts["imagesMatched"] += 1
            counts["pixelsMatched"] += 1
        elif baseline == frozen and _same_pixels(store.images / f"{saved['id']}.png", scratch.images / f"{fresh['id']}.png"):
            # Same picture, different file bytes: PNG compression differs between systems.
            encoding_only = True
            counts["pixelsMatched"] += 1
        else:
            row["differences"].append(dict(field="image", label="Image changed", expected=frozen, actual=regenerated_png))
        row["encodingOnly"] = encoding_only
        content_ok = True
        for field, label, read in CONTENT_FIELDS:
            if read(saved) != read(fresh):
                content_ok = False
                row["differences"].append(dict(field=field, label=label, expected=read(saved), actual=read(fresh)))
        counts["tasksMatched"] += content_ok
        proof_saved = _digest(store.images / f"{saved['id']}.explanation.png")
        proof_fresh = _digest(scratch.images / f"{fresh['id']}.explanation.png")
        row.update(proofSavedSha256=proof_saved, proofRegeneratedSha256=proof_fresh,
                   proofMatched=(proof_saved is not None and proof_saved == proof_fresh)
                   or _same_pixels(store.images / f"{saved['id']}.explanation.png", scratch.images / f"{fresh['id']}.explanation.png"))
        counts["proofImagesMatched"] += row["proofMatched"]
        row["result"] = row["differences"][0]["label"] if row["differences"] else "Pixels identical" if encoding_only else "Matched"
        rows.append(row)
    for key, where in [(k, "saved benchmark") for k in expected_dupes] + [(k, "regeneration") for k in actual_dupes]:
        rows.append(dict(setIndex=key[0], variant=key[1], result="Duplicate task key",
                         differences=[dict(field="task", label=f"Duplicate task key in {where}")]))
    return rows, counts


def _environment():
    import networkx
    import PIL
    return dict(python=platform.python_version(), pillow=PIL.__version__, networkx=networkx.__version__,
                platform=platform.platform(terse=True))


def run_check(store, experiment_id):
    with _locks_guard:
        lock = _locks.setdefault(experiment_id, threading.Lock())
    if not lock.acquire(blocking=False):
        raise CheckRunning("A reproducibility check is already running for this benchmark.")
    try:
        return _run(store, experiment_id)
    finally:
        lock.release()


def _run(store, experiment_id):
    experiment = store.experiment(experiment_id)
    if experiment is None:
        raise KeyError(experiment_id)
    tasks = store.tasks(experiment_id)
    config = experiment.get("configuration") or {}
    record = dict(id=uuid4().hex, experimentId=experiment_id, startedAt=_now(),
                  configuration=dict(seed=config.get("seed"), difficulty=config.get("difficulty"), sets=config.get("taskCount"),
                                     mode=config.get("mode"), generatorVersion=experiment.get("generatorVersion"),
                                     inputFingerprint=experiment.get("inputFingerprint"),
                                     generator="backend.service.generate_experiment → comparison.generate_controlled_benchmark"),
                  environment=_environment(), missing=[], tasks=[], counts=dict(expectedTasks=len(tasks)))
    record["missing"] = (["configuration.mode = controlled-network-benchmark"] if config.get("mode") != CONTROLLED_MODE
                         else _missing_fields(experiment, tasks))
    if record["missing"]:
        record.update(status="incomplete", finishedAt=_now())
        _save(store, record)
        return record
    try:
        with TemporaryDirectory() as tmp:
            scratch = Store(Path(tmp))
            regenerated = generate_experiment(scratch, config, f"reproducibility-{record['id']}")
            rows, counts = compare(store, tasks, scratch, scratch.tasks(regenerated["id"]),
                                   keep=store.root / "reproducibility" / record["id"])
    except Exception as error:  # Shown to the judge as "Verification could not run"; never swallowed.
        record.update(status="error", error=f"Verification could not run: {type(error).__name__}: {error}", finishedAt=_now())
        _save(store, record)
        return record
    counts["totalSets"] = config.get("taskCount")
    record.update(tasks=rows, counts=counts, regeneratedInputFingerprint=regenerated.get("inputFingerprint"),
                  fingerprintMatched=regenerated.get("inputFingerprint") == experiment.get("inputFingerprint"),
                  manifest=manifest_match(experiment, tasks))
    clean = (counts["pixelsMatched"] == counts["tasksMatched"] == counts["baselineImagesMatched"] == len(tasks)
             == counts["regeneratedTasks"] and all(r["result"] in PASSING for r in rows))
    record.update(status="verified" if clean else "mismatch", finishedAt=_now())
    _save(store, record)
    return record


def summary(record):
    c = record.get("counts", {})
    if record["status"] == "verified":
        total, pixels = c["expectedTasks"], c.get("pixelsMatched", c.get("imagesMatched"))
        note = "" if c["imagesMatched"] == total else (
            f" PNG file bytes identical for {c['imagesMatched']} of {total}: this system compresses PNGs differently.")
        return (f"Reproducibility verified: clean image pixels {pixels} of {total} identical, "
                f"task records {c['tasksMatched']} of {total} matched.{note}")
    if record["status"] == "incomplete":
        return "Cannot verify: missing " + "; ".join(record["missing"])
    if record["status"] == "error":
        return record["error"]
    bad = [r for r in record["tasks"] if r["result"] not in PASSING]
    return f"Mismatch in {len(bad)} task(s): " + "; ".join(
        f"set {r['setIndex'] + 1 if r['setIndex'] is not None else '?'} {r['variant']}: {r['result']}" for r in bad)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("experiment_id")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "backend" / "data")
    args = parser.parse_args()
    record = run_check(Store(args.data_dir), args.experiment_id)
    print(summary(record))
    sys.exit(0 if record["status"] == "verified" else 1)


if __name__ == "__main__":
    main()
