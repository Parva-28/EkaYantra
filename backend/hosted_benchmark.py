"""Run a provider adapter on the frozen hosted comparison."""
import json
from pathlib import Path
import sqlite3
import time

from .benchmark import fingerprint
from .evaluation import new_evaluation, read_question_png, run_evaluation
from .storage import Store
from .submission_audit import HOSTED


def run_frozen_hosted(*, model, provider, api, settings, study, credential, launch, pause_seconds, resume=False,
                      experiment_id=HOSTED, manifest_name="controlled-network-benchmark-v1.json", request_timeout=75):
    root = Path(__file__).resolve().parent.parent
    store = Store(root / "backend" / "data")
    experiment = store.experiment(experiment_id)
    tasks = store.tasks(experiment_id)
    manifest_path = root / "benchmarks" / manifest_name
    expected = json.loads(manifest_path.read_text(encoding="utf-8"))["fingerprint"]
    if not experiment or len(tasks)!=16 or fingerprint(dict(experiment=experiment,tasks=tasks))!=expected:
        raise SystemExit("The saved hosted experiment does not match the 16-diagram frozen manifest.")
    for task in tasks:
        read_question_png(store, task)
    previous = next((run for run in store.evaluations(experiment_id) if run.get("study")==study), None)
    resuming = previous and previous["status"] == "interrupted" and resume
    requests = len(tasks) if previous is None else 0
    if resuming:
        requests = len(tasks) - len(previous["results"]) - int(bool(previous.get("inFlight")) or not previous.get("trackInFlight"))
        requests = max(0, requests)
    print(f"{provider} / {model}. Up to {requests} new requests. Zero retries.", flush=True)
    print(f"{credential} is {'configured' if api else 'missing'}.", flush=True)
    if previous:
        print_summary(previous)
    if not launch or (previous and not resuming):
        return
    if api is None:
        raise SystemExit(f"Set {credential} in backend/.env.local or the backend terminal.")
    run = new_evaluation(experiment, model, provider, settings)
    run.update(providerApi=api.endpoint_name, inputFingerprint=experiment["inputFingerprint"], study=study, trackInFlight=True)
    try:
        if resuming:
            saved = requeue_interrupted(store, previous["id"], tasks)
            created = saved is not None
            if not created:
                raise SystemExit("The interrupted run is no longer available to resume.")
        else:
            saved, created = store.enqueue_evaluation(run, f"{study}-frozen-v1")
    except sqlite3.IntegrityError:
        raise SystemExit("Another evaluation is active. Wait for it to finish.") from None
    if created:
        run_evaluation(store, api, saved, pause_seconds=pause_seconds, max_new_tasks=requests,
                       request_timeout=request_timeout)
    print_summary(next(record for record in store.evaluations(experiment_id) if record["id"]==saved["id"]))


def requeue_interrupted(store, run_id, tasks):
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM evaluation_runs WHERE id=?", (run_id,)).fetchone()
        if not row or store._evaluation_record(row)["status"] != "interrupted":
            return None
        db.execute("""UPDATE evaluation_runs SET status='interrupted'
                      WHERE status IN ('queued','running') AND lease_until<=?""", (time.time(),))
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='investigations'").fetchone():
            if db.execute("SELECT 1 FROM investigations WHERE status='running' AND lease>?", (time.time(),)).fetchone():
                raise sqlite3.IntegrityError("An investigation is already running.")
        run = json.loads(row["record"])
        attempted = {result["taskId"] for result in run["results"]}
        unknown = run.pop("inFlight", None)
        if not run.get("trackInFlight"):
            task = next((item for item in tasks if item["id"] not in attempted), None)
            if task is not None:
                prompt = task["question"] + "\n\n" + run["requestSettings"]["responseInstruction"]
                unknown = dict(taskId=task["id"], expectedAnswer=task["referenceAnswer"],
                               question=task["question"], imageSha256=task["imageSha256"],
                               modelInputPrompt=prompt)
        if unknown and unknown["taskId"] not in attempted:
            unknown.update(status="error", error="Interrupted request. Provider outcome unknown.",
                           latencyMs=None)
            run["results"].append(unknown)
            run["summary"]["error"] += 1
        run.update(trackInFlight=True, status="queued")
        db.execute("UPDATE evaluation_runs SET status='queued',lease_until=?,record=? WHERE id=?",
                   (time.time()+180, json.dumps(run), run_id))
        return run


def print_summary(run):
    print(f"Saved run {run['id']}: {run['status']}, {len(run['results'])}/{run['taskCount']} attempted.")
    print(run["summary"])
    error = next((result.get("error") for result in run["results"] if result.get("error")), None)
    if error:
        print(error)
