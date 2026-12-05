"""Cross-family study: every generator family and question type, evaluated on hosted vision models.

    python -m backend.cross_family --generate          # create or reuse the frozen tasks, write the manifest
    python -m backend.cross_family --verify            # regenerate from seeds and compare every clean PNG hash
    python -m backend.cross_family --plan              # show planned requests per model (no inference)
    python -m backend.cross_family --run MODEL [...]   # evaluate; stops a model on its first provider error
    python -m backend.cross_family --rescore REASON    # re-grade saved replies after a grader fix (no requests)
    python -m backend.cross_family --report            # check saved grades and write the scorecard
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from .evaluation import new_evaluation, read_question_png, run_evaluation, score_answer
from .generation import FAMILY_QUESTION_TYPES
from .groq_vision import GroqVision, MODEL as GROQ_MODEL, PROVIDER as GROQ_PROVIDER
from .nvidia_vision import NvidiaVision, PROVIDER as NVIDIA_PROVIDER
from .service import generate_experiment
from .settings import read_settings
from .storage import Store

STUDY = "cross-family-v1"
TASKS_PER_COMBINATION = 4
DIFFICULTY = "medium"
MAX_ATTEMPTS = 3
ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "benchmarks" / f"{STUDY}.json"
REPORT = ROOT / "submission" / "cross-family-results.json"
SCORECARD = ROOT / "submission" / "CROSS-FAMILY-FINDINGS.md"

NEMOTRON = "nvidia/nemotron-3.5-super-vl-120b-a12b"
MISTRAL = "mistralai/mistral-large-4-1t-a52b"
MODEL_IDS = (MISTRAL, NEMOTRON, GROQ_MODEL)

# Skill each family exercises; used to group the scorecard.
SKILLS = {
    "network-diagrams": "Trace connections", "flowcharts": "Trace connections", "access-plans": "Trace connections",
    "geometry-grids": "Spatial reasoning", "object-scenes": "Spatial reasoning", "chest-phantoms": "Spatial reasoning",
    "solar-thermal": "Spatial reasoning", "inspection": "Spatial reasoning", "flood-maps": "Map reading",
    "air-stations": "Map reading", "financial-charts": "Read charts", "bar-pie-charts": "Read charts",
    "electricity": "Read charts", "earthquakes": "Read charts", "ecg-strips": "Read charts",
    "river-gauges": "Read charts", "cold-chain": "Read charts", "table-grids": "Read tables and documents",
    "lab-reports": "Read tables and documents", "water-reports": "Read tables and documents",
}


def models():
    groq_key = read_settings(("GROQ_API_KEY",))["GROQ_API_KEY"]
    return {
        MISTRAL: dict(provider=NVIDIA_PROVIDER, pause=2, timeout=240,
                      settings={"maxOutputTokens": 2048, "requestTimeoutSeconds": 240},
                      adapter=lambda: NvidiaVision(MISTRAL, max_tokens=2048)),
        NEMOTRON: dict(provider=NVIDIA_PROVIDER, pause=2, settings={"maxOutputTokens": 512, "thinking": "disabled"},
                       adapter=lambda: NvidiaVision(NEMOTRON, max_tokens=512,
                                                    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                                                    reported_models=("private/nvidia/nemotron-3.5-super-120b-a12b",))),
        # Groq's free tier allows 8,000 tokens per minute; one clean PNG costs a few thousand.
        GROQ_MODEL: dict(provider=GROQ_PROVIDER, pause=45, settings={"maxOutputTokens": 128, "reasoningEffort": "none"},
                         adapter=(lambda: GroqVision(groq_key)) if groq_key else None),
    }


def combinations():
    return [(family, kind) for family in sorted(FAMILY_QUESTION_TYPES) for kind in FAMILY_QUESTION_TYPES[family]]


def configuration(family, kind):
    return dict(family=family, questionType=kind, difficulty=DIFFICULTY, taskCount=TASKS_PER_COMBINATION,
                seed=f"{STUDY}-{family}-{kind}", name=f"Cross-family study · {family} · {kind}")


def generate(store):
    entries = []
    for family, kind in combinations():
        record = generate_experiment(store, configuration(family, kind), f"{STUDY}:{family}:{kind}")
        tasks = store.tasks(record["id"])
        entries.append(dict(family=family, questionType=kind, seed=configuration(family, kind)["seed"],
                            experimentId=record["id"], imageSha256=[t["imageSha256"] for t in tasks]))
        print(f"{family:18} {kind:20} {record['id']}", flush=True)
    body = dict(study=STUDY, difficulty=DIFFICULTY, tasksPerCombination=TASKS_PER_COMBINATION, combinations=entries)
    body["fingerprint"] = sha256(json.dumps([[e["family"], e["questionType"], e["seed"], e["imageSha256"]]
                                             for e in entries]).encode()).hexdigest()
    MANIFEST.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"{len(entries)} combinations, {sum(len(e['imageSha256']) for e in entries)} tasks. Manifest: {MANIFEST}")


def manifest():
    if not MANIFEST.is_file():
        raise SystemExit("Run --generate first.")
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def verify(store):
    problems = []
    with TemporaryDirectory() as tmp:
        scratch = Store(Path(tmp))
        for entry in manifest()["combinations"]:
            saved = store.tasks(entry["experimentId"])
            if [t["imageSha256"] for t in saved] != entry["imageSha256"]:
                problems.append(f"{entry['family']}/{entry['questionType']}: saved tasks differ from manifest")
            for task in saved:
                read_question_png(store, task)
            key = f"verify:{entry['family']}:{entry['questionType']}"
            fresh = generate_experiment(scratch, configuration(entry["family"], entry["questionType"]), key)
            if [t["imageSha256"] for t in scratch.tasks(fresh["id"])] != entry["imageSha256"]:
                problems.append(f"{entry['family']}/{entry['questionType']}: seed did not reproduce the images")
    print("\n".join(problems) or "All clean PNG hashes match the manifest and regenerate from their seeds.")
    return not problems


def study_runs(store, experiment_id, model):
    return [run for run in store.evaluations(experiment_id) if run.get("study") == STUDY and run["model"] == model]


def plan(store, selected):
    entries = manifest()["combinations"]
    for model in selected:
        pending = [e for e in entries if not any(r["status"] == "completed" for r in study_runs(store, e["experimentId"], model))]
        print(f"{model}: {len(pending)} experiments pending, up to {len(pending) * TASKS_PER_COMBINATION} requests. Zero retries.")


def run(store, selected):
    catalog = models()
    for model in selected:
        spec = catalog[model]
        if spec["adapter"] is None:
            print(f"{model}: credential missing, skipped.")
            continue
        sent_any = False
        for entry in manifest()["combinations"]:
            eid = entry["experimentId"]
            previous = study_runs(store, eid, model)
            if any(r["status"] == "completed" for r in previous):
                continue
            if len(previous) >= MAX_ATTEMPTS:
                print(f"{model}: {entry['family']}/{entry['questionType']} reached {MAX_ATTEMPTS} attempts, skipped.")
                continue
            if sent_any:
                time.sleep(spec["pause"])  # keep provider pacing across experiment boundaries too
            sent_any = True
            record = new_evaluation(store.experiment(eid), model, spec["provider"], dict(spec["settings"]))
            record.update(providerApi="chat/completions", study=STUDY, trackInFlight=True)
            saved, created = store.enqueue_evaluation(record, f"{STUDY}:{model}:attempt{len(previous) + 1}")
            if created:
                run_evaluation(store, spec["adapter"](), saved, pause_seconds=spec["pause"],
                               request_timeout=spec.get("timeout", 75))
            final = next(r for r in store.evaluations(eid) if r["id"] == saved["id"])
            print(f"{model}: {entry['family']}/{entry['questionType']} {final['status']} {final['summary']}", flush=True)
            if final["status"] != "completed":
                error = next((r.get("error") for r in final["results"] if r.get("error")), "incomplete")
                print(f"{model}: stopped after a provider error. {error} Re-run later to continue.", flush=True)
                break


def rescore(store, reason):
    """Re-grade saved replies after a grader fix. Sends no requests; notes each change on the run."""
    from datetime import datetime, timezone
    from .comparison import run_metrics
    changed_total = 0
    for entry in manifest()["combinations"]:
        tasks = {t["id"]: t for t in store.tasks(entry["experimentId"])}
        for run in store.evaluations(entry["experimentId"]):
            if run.get("study") != STUDY or run["status"] in ("queued", "running"):
                continue
            changed = 0
            for result in run["results"]:
                if result["status"] not in ("correct", "incorrect", "unscorable") or result.get("providerStatus") == "incomplete":
                    continue
                status, answer, matches = score_answer(tasks[result["taskId"]], result["prediction"])
                if status != result["status"]:
                    result.update(status=status, parsedAnswer=answer, matchedMisconceptions=matches)
                    changed += 1
            if not changed:
                continue
            run["summary"] = {name: sum(r["status"] == name for r in run["results"])
                              for name in ("correct", "incorrect", "unscorable", "error")}
            run["metrics"] = run_metrics(list(tasks.values()), run["results"])
            run.setdefault("rescoring", []).append(dict(at=datetime.now(timezone.utc).isoformat(), reason=reason, changed=changed))
            with store.connect() as db:
                db.execute("UPDATE evaluation_runs SET record=? WHERE id=? AND status NOT IN ('queued','running')",
                           (json.dumps(run), run["id"]))
            changed_total += changed
            print(f"{run['model']}: {entry['family']}/{entry['questionType']} {changed} grades changed")
    print(f"Rescored saved replies. {changed_total} grades changed. No requests sent.")


def build_report(store):
    data = manifest()
    rows, totals, skills, mismatches = [], {}, {}, 0
    for entry in data["combinations"]:
        tasks = {t["id"]: t for t in store.tasks(entry["experimentId"])}
        answers = Counter(str(t["referenceAnswer"]).strip().casefold() for t in tasks.values())
        row = dict(family=entry["family"], questionType=entry["questionType"], skill=SKILLS.get(entry["family"], "Other"),
                   experimentId=entry["experimentId"], tasks=len(tasks), majorityBaseline=max(answers.values()), models={})
        for model in MODEL_IDS:
            done = [r for r in study_runs(store, entry["experimentId"], model) if r["status"] == "completed"]
            if not done:
                continue
            latest = done[0]
            counts = Counter()
            for result in latest["results"]:
                if result["status"] in ("correct", "incorrect", "unscorable"):
                    rescored, _, _ = score_answer(tasks[result["taskId"]], result["rawResponse"])
                    mismatches += rescored != result["status"]
                counts[result["status"]] += 1
            stats = dict(correct=counts["correct"], graded=counts["correct"] + counts["incorrect"],
                         unscorable=counts["unscorable"], error=counts["error"], attempted=len(latest["results"]))
            row["models"][model] = dict(stats, runId=latest["id"])
            for bucket in (totals.setdefault(model, Counter()), skills.setdefault((row["skill"], model), Counter())):
                bucket.update(stats)
        rows.append(row)
    return dict(study=STUDY, manifestFingerprint=data["fingerprint"], tasksPerCombination=TASKS_PER_COMBINATION,
                gradeMismatches=mismatches, rows=rows,
                totals={m: dict(totals[m]) for m in MODEL_IDS if m in totals},
                skills=[dict(skill=s, model=m, **dict(c)) for (s, m), c in sorted(skills.items())])


def report(store):
    body = build_report(store)
    REPORT.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    SCORECARD.write_text(markdown(body), encoding="utf-8")
    print(f"Wrote {REPORT} and {SCORECARD}. Saved grades that changed on rescoring: {body['gradeMismatches']}.")
    return body


def _cell(stats):
    return f"{stats['correct']}/{stats['graded']}" + (f" ({stats['unscorable']} unscorable)" if stats["unscorable"] else "")


def markdown(body):
    names = list(body["totals"])
    lines = [f"# Cross-family study ({body['study']})", "",
             f"Every generator family and question type, {body['tasksPerCombination']} frozen tasks each. "
             "Each model received the clean PNG, the question, its assumptions and the answer-format instruction. "
             "References come from the generators' independent checkers, not from any model. "
             "Cells show correct / graded. Unscorable replies and request errors are excluded from the denominator and listed.", "",
             "## Totals", "", "| Model | Correct / graded | Accuracy | Unscorable | Request errors | Attempted |",
             "|---|---:|---:|---:|---:|---:|"]
    for model, t in body["totals"].items():
        accuracy = f"{100 * t['correct'] / t['graded']:.0f}%" if t["graded"] else "n/a"
        lines.append(f"| `{model}` | {t['correct']}/{t['graded']} | {accuracy} | {t.get('unscorable', 0)} | {t.get('error', 0)} | {t['attempted']} |")
    lines += ["", "## By visual skill", "", "| Skill | " + " | ".join(f"`{n}`" for n in names) + " |",
              "|---|" + "---:|" * len(names)]
    for skill in sorted({s["skill"] for s in body["skills"]}):
        cells = []
        for name in names:
            s = next((x for x in body["skills"] if x["skill"] == skill and x["model"] == name), None)
            cells.append(f"{s['correct']}/{s['graded']}" if s else "—")
        lines.append(f"| {skill} | " + " | ".join(cells) + " |")
    lines += ["", "## By family and question type", "",
              "| Family | Question | Majority-answer baseline | " + " | ".join(f"`{n}`" for n in names) + " |",
              "|---|---|---:|" + "---:|" * len(names)]
    for row in body["rows"]:
        cells = [_cell(row["models"][n]) if n in row["models"] else "—" for n in names]
        lines.append(f"| {row['family']} | {row['questionType']} | {row['majorityBaseline']}/{row['tasks']} | " + " | ".join(cells) + " |")
    lines += ["", "Small samples (four tasks per question type) show where to look, not stable rankings. "
              "Open a run in the app (experiment → Run details & task review) to see each image, raw reply and proof.", ""]
    return "\n".join(lines)


REVIEW_STYLE = """
body{font:16px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1100px;padding:16px;color:#14212b;background:#f7f9fa}
h1{margin-bottom:4px}section{background:#fff;border:1px solid #dce4e9;border-radius:10px;padding:16px;margin:16px 0}
.task{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;border-top:1px solid #dce4e9;padding-top:12px;margin-top:12px}
img{max-width:100%;border:1px solid #dce4e9;border-radius:6px;background:#fff}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid #e6edf1;padding:4px 6px;text-align:left;vertical-align:top}.correct{color:#067647}.incorrect{color:#b42318}
.unscorable,.error{color:#9a6700}code{white-space:pre-wrap;word-break:break-word}summary{cursor:pointer;font-weight:600}
@media (max-width:760px){.task{grid-template-columns:1fr}}
@media (prefers-color-scheme:dark){body{background:#0f171d;color:#e6edf1}section{background:#16222b;border-color:#2b3a45}}
"""


def review_html(store, body):
    """Self-contained offline review; images load from images/ beside the page."""
    from html import escape
    names = list(body["totals"])
    parts = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
             f"<title>Cross-family review</title><style>{REVIEW_STYLE}</style></head><body>",
             "<h1>Cross-family study · offline review</h1>",
             f"<p>{len(body['rows'])} question types across {len({r['family'] for r in body['rows']})} image families, "
             f"{body['tasksPerCombination']} frozen tasks each. Look at the clean image first, then open <em>Reveal proof</em>. "
             "Model replies are the raw saved text.</p><section><h2>Totals</h2><table><tr><th>Model</th><th>Correct / graded</th><th>Attempted</th></tr>"]
    for model, t in body["totals"].items():
        parts.append(f"<tr><td>{escape(model)}</td><td>{t['correct']}/{t['graded']}</td><td>{t['attempted']}</td></tr>")
    parts.append("</table></section>")
    for row in body["rows"]:
        runs = {m: next(r for r in store.evaluations(row["experimentId"]) if r["id"] == row["models"][m]["runId"])
                for m in names if m in row["models"]}
        parts.append(f"<section><h2>{escape(row['family'])} · {escape(row['questionType'])}</h2>"
                     f"<p>Skill: {escape(row['skill'])}. Majority-answer baseline {row['majorityBaseline']}/{row['tasks']}. "
                     + " · ".join(f"{escape(m)}: {row['models'][m]['correct']}/{row['models'][m]['graded']}" for m in runs) + "</p>")
        for task in store.tasks(row["experimentId"]):
            replies = []
            for model, saved in runs.items():
                result = next((r for r in saved["results"] if r["taskId"] == task["id"]), None)
                if result:
                    text = result.get("rawResponse") if result["status"] != "error" else result.get("error")
                    replies.append(f"<tr><td>{escape(model)}</td><td class='{result['status']}'>{result['status']}</td>"
                                   f"<td><code>{escape(str(text or ''))}</code></td></tr>")
            parts.append(f"<div class='task'><div><img loading='lazy' src='images/{task['id']}.png' alt='Clean input for {escape(task['title'])}'></div>"
                         f"<div><p><strong>{escape(task['question'])}</strong></p><p>{escape(task['assumptions'])}</p>"
                         f"<p>Image SHA-256 <code>{task['imageSha256'][:16]}…</code></p>"
                         f"<details><summary>Saved model replies</summary><table>{''.join(replies)}</table></details>"
                         f"<details><summary>Reveal proof</summary><p>Reference answer: <strong>{escape(str(task['referenceAnswer']))}</strong></p>"
                         f"<p>{escape(task['explanation'])}</p><img loading='lazy' src='images/{task['id']}.explanation.png' alt='Proof'></details></div></div>")
        parts.append("</section>")
    parts.append("</body></html>")
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--run", nargs="+", choices=MODEL_IDS, metavar="MODEL")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--rescore", metavar="REASON", help="re-grade saved replies after a grader fix")
    args = parser.parse_args()
    store = Store(ROOT / "backend" / "data")
    if args.generate:
        generate(store)
    if args.verify and not verify(store):
        raise SystemExit(1)
    if args.plan:
        plan(store, MODEL_IDS)
    if args.run:
        run(store, args.run)
    if args.rescore:
        rescore(store, args.rescore)
    if args.report:
        report(store)


if __name__ == "__main__":
    main()
