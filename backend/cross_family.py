"""Frozen multi-model studies: every family at medium difficulty, and a difficulty sweep.

    python -m backend.cross_family [--study difficulty] --generate   # create or reuse frozen tasks, write the manifest
    python -m backend.cross_family [--study difficulty] --verify     # regenerate from seeds and compare every PNG hash
    python -m backend.cross_family [--study difficulty] --plan       # planned requests per model (no inference)
    python -m backend.cross_family [--study difficulty] --run MODEL  # evaluate; a model stops on its first provider error
    python -m backend.cross_family [--study difficulty] --rescore R  # re-grade saved replies after a grader fix
    python -m backend.cross_family [--study difficulty] --report     # check saved grades and write the scorecard
"""
import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from .evaluation import LocalVision, format_revision, new_evaluation, read_question_png, run_evaluation, score_answer
from .generation import FAMILY_QUESTION_TYPES
from .groq_vision import GroqVision, MODEL as GROQ_MODEL, PROVIDER as GROQ_PROVIDER
from .nvidia_vision import NvidiaVision, PROVIDER as NVIDIA_PROVIDER
from .service import generate_experiment
from .settings import read_settings
from .storage import Store

ROOT = Path(__file__).resolve().parent.parent
MAX_ATTEMPTS = 5
LEVELS = ("easy", "medium", "hard")

MISTRAL = "mistralai/mistral-large-4-1t-a52b"
NEMOTRON = "nvidia/nemotron-3.5-super-vl-120b-a12b"
NANO = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"
LOCAL_QWEN = "local/Qwen3VL-2B-Instruct-Q4_K_M"
LOCAL_SMOL = "local/SmolVLM-500M-Instruct-Q8_0"
# Largest first, so tables read as a size ladder. Groq stays a valid --run choice so saved attempts remain readable,
# but its free plan caps this model at 200,000 tokens a day (about 95 image requests), too few for 216 tasks.
MODEL_IDS = (MISTRAL, NEMOTRON, NANO, GROQ_MODEL, LOCAL_QWEN, LOCAL_SMOL)
REPORTED_MODELS = tuple(model for model in MODEL_IDS if model != GROQ_MODEL)
NOTES = ("Qwen 3.8 27B on Groq is in the 16-diagram network study but not here: Groq's free plan allows 200,000 tokens a day "
         "(about 95 image requests), which cannot cover this study's tasks.",)

SKILLS = {
    "network-diagrams": "Trace connections", "flowcharts": "Trace connections", "access-plans": "Trace connections",
    "geometry-grids": "Spatial reasoning", "object-scenes": "Spatial reasoning", "chest-phantoms": "Spatial reasoning",
    "solar-thermal": "Spatial reasoning", "inspection": "Spatial reasoning", "flood-maps": "Map reading",
    "air-stations": "Map reading", "financial-charts": "Read charts", "bar-pie-charts": "Read charts",
    "electricity": "Read charts", "earthquakes": "Read charts", "ecg-strips": "Read charts",
    "river-gauges": "Read charts", "cold-chain": "Read charts", "table-grids": "Read tables and documents",
    "lab-reports": "Read tables and documents", "water-reports": "Read tables and documents",
}
# Each type gets harder by structure (more nodes, cells, objects, rows) or by precision (a smaller margin).
SWEEP_TYPES = (("network-diagrams", "reachability"), ("geometry-grids", "grid-path"), ("object-scenes", "counting"),
               ("table-grids", "cell-lookup"), ("river-gauges", "water-threshold"), ("lab-reports", "lab-range"))


@dataclass(frozen=True)
class Study:
    name: str
    title: str
    slug: str
    tasks: int
    sweep: bool
    manifest_path: Path
    report_path: Path
    findings_path: Path

    def entries(self):
        if self.sweep:
            return [(family, kind, level) for family, kind in SWEEP_TYPES for level in LEVELS]
        return [(family, kind, "medium") for family in sorted(FAMILY_QUESTION_TYPES) for kind in FAMILY_QUESTION_TYPES[family]]

    def configuration(self, family, kind, level):
        name = f"{self.title} · {family} · {kind}" + (f" · {level}" if self.sweep else "")
        return dict(family=family, questionType=kind, difficulty=level, taskCount=self.tasks,
                    seed=f"{self.name}-{family}-{kind}", name=name)

    def request_key(self, family, kind, level):
        return f"{self.name}:{family}:{kind}" + (f":{level}" if self.sweep else "")

    def group(self, family, level):
        return level.capitalize() if self.sweep else SKILLS.get(family, "Other")


def _study(name, title, slug, tasks, sweep):
    return Study(name, title, slug, tasks, sweep, ROOT / "benchmarks" / f"{name}.json",
                 ROOT / "submission" / f"{slug}-results.json", ROOT / "submission" / f"{slug.upper()}-FINDINGS.md")


CROSS = _study("cross-family-v1", "Cross-family study", "cross-family", 4, False)
SWEEP = _study("difficulty-sweep-v1", "Difficulty sweep", "difficulty-sweep", 4, True)
STUDIES = {"cross-family": CROSS, "difficulty": SWEEP}


def models():
    groq_key = read_settings(("GROQ_API_KEY",))["GROQ_API_KEY"]
    thinking_off = {"chat_template_kwargs": {"enable_thinking": False}}
    local = dict(provider=LocalVision.name, pause=0, timeout=180, adapter=LocalVision,
                 settings={"maxOutputTokens": 128, "temperature": 0})
    return {
        MISTRAL: dict(provider=NVIDIA_PROVIDER, pause=2, timeout=240,
                      settings={"maxOutputTokens": 2048, "requestTimeoutSeconds": 240},
                      adapter=lambda: NvidiaVision(MISTRAL, max_tokens=2048)),
        NEMOTRON: dict(provider=NVIDIA_PROVIDER, pause=2, settings={"maxOutputTokens": 512, "thinking": "disabled"},
                       adapter=lambda: NvidiaVision(NEMOTRON, max_tokens=512, extra_body=thinking_off,
                                                    reported_models=("private/nvidia/nemotron-3.5-super-120b-a12b",))),
        NANO: dict(provider=NVIDIA_PROVIDER, pause=2, settings={"maxOutputTokens": 512, "thinking": "disabled"},
                   adapter=lambda: NvidiaVision(NANO, max_tokens=512, extra_body=thinking_off)),
        GROQ_MODEL: dict(provider=GROQ_PROVIDER, pause=45, settings={"maxOutputTokens": 128, "reasoningEffort": "none"},
                         adapter=(lambda: GroqVision(groq_key)) if groq_key and read_settings(("EKAYANTRA_GROQ_STUDY",))["EKAYANTRA_GROQ_STUDY"] == "1" else None,
                         skip_reason="Groq's free daily token cap (200,000) is too small for this study; set EKAYANTRA_GROQ_STUDY=1 to try anyway"),
        LOCAL_QWEN: local,
        LOCAL_SMOL: local,
    }


def generate(store, study=CROSS):
    entries = []
    for family, kind, level in study.entries():
        config = study.configuration(family, kind, level)
        record = generate_experiment(store, config, study.request_key(family, kind, level))
        tasks = store.tasks(record["id"])
        entry = dict(family=family, questionType=kind, seed=config["seed"], experimentId=record["id"],
                     imageSha256=[t["imageSha256"] for t in tasks])
        if study.sweep:
            entry["difficulty"] = level
        entries.append(entry)
        print(f"{family:18} {kind:20} {level:7} {record['id']}", flush=True)
    body = dict(study=study.name, tasksPerCombination=study.tasks, combinations=entries)
    if not study.sweep:
        body["difficulty"] = "medium"
    key = [[e["family"], e["questionType"], e["seed"], e["imageSha256"]] + ([e["difficulty"]] if study.sweep else [])
           for e in entries]
    body["fingerprint"] = sha256(json.dumps(key).encode()).hexdigest()
    study.manifest_path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"{len(entries)} combinations, {sum(len(e['imageSha256']) for e in entries)} tasks. Manifest: {study.manifest_path}")


def manifest(study=CROSS):
    if not study.manifest_path.is_file():
        raise SystemExit("Run --generate first.")
    return json.loads(study.manifest_path.read_text(encoding="utf-8"))


def _level(entry):
    return entry.get("difficulty", "medium")


def verify(store, study=CROSS):
    problems = []
    with TemporaryDirectory() as tmp:
        scratch = Store(Path(tmp))
        for entry in manifest(study)["combinations"]:
            family, kind, level = entry["family"], entry["questionType"], _level(entry)
            saved = store.tasks(entry["experimentId"])
            if [t["imageSha256"] for t in saved] != entry["imageSha256"]:
                problems.append(f"{family}/{kind}/{level}: saved tasks differ from manifest")
            for task in saved:
                read_question_png(store, task)
            fresh = generate_experiment(scratch, study.configuration(family, kind, level), "verify:" + study.request_key(family, kind, level))
            if [t["imageSha256"] for t in scratch.tasks(fresh["id"])] != entry["imageSha256"]:
                problems.append(f"{family}/{kind}/{level}: seed did not reproduce the images")
    print("\n".join(problems) or "All clean PNG hashes match the manifest and regenerate from their seeds.")
    return not problems


def study_runs(store, experiment_id, model, study=CROSS, kind=None):
    """Saved attempts for one model. With kind, only attempts made under the current answer-format revision."""
    runs = [run for run in store.evaluations(experiment_id) if run.get("study") == study.name and run["model"] == model]
    return [run for run in runs if run.get("formatRevision", 1) == format_revision(kind)] if kind else runs


def plan(store, selected, study=CROSS):
    entries = manifest(study)["combinations"]
    for model in selected:
        pending = [e for e in entries if not any(r["status"] == "completed"
                                                 for r in study_runs(store, e["experimentId"], model, study, e["questionType"]))]
        print(f"{model}: {len(pending)} experiments pending, up to {len(pending) * study.tasks} requests. Zero retries.")


def run(store, selected, study=CROSS):
    catalog = models()
    for model in selected:
        spec = catalog[model]
        if spec["adapter"] is None:
            print(f"{model}: skipped. {spec.get('skip_reason', 'Credential missing.')}")
            continue
        sent_any = False
        consecutive_failures = 0
        for entry in manifest(study)["combinations"]:
            eid, label = entry["experimentId"], f"{entry['family']}/{entry['questionType']}/{_level(entry)}"
            previous = study_runs(store, eid, model, study, entry["questionType"])
            if any(r["status"] == "completed" for r in previous):
                continue
            if len(previous) >= MAX_ATTEMPTS:
                print(f"{model}: {label} reached {MAX_ATTEMPTS} attempts, skipped.")
                continue
            if sent_any:
                time.sleep(spec["pause"])  # keep provider pacing across experiment boundaries too
            sent_any = True
            final = evaluate_experiment(store, spec, model, eid, study.name, entry["questionType"], len(previous) + 1)
            print(f"{model}: {label} {final['status']} {final['summary']}", flush=True)
            if final["status"] == "completed":
                consecutive_failures = 0
                continue
            consecutive_failures += 1
            error, stop = provider_failure(final, consecutive_failures)
            if stop:
                print(f"{model}: stopped after a provider error. {error} Re-run later to continue.", flush=True)
                break
            print(f"{model}: {error} Continuing with the next set; the failed one is retried in a later pass.", flush=True)


def evaluate_experiment(store, spec, model, eid, study_name, kind, attempt, extra_settings=None):
    """One saved, resumable attempt of one model on one experiment. Returns the final run record."""
    settings = dict(spec["settings"], **(extra_settings or {}))
    record = new_evaluation(store.experiment(eid), model, spec["provider"], settings)
    revision = format_revision(kind)
    # The run's database lease must outlast its slowest single request, or a long reply marks the run interrupted.
    record.update(providerApi="chat/completions", study=study_name, trackInFlight=True,
                  leaseSeconds=spec.get("timeout", 75) + 90, formatRevision=revision)
    saved, created = store.enqueue_evaluation(
        record, f"{study_name}:{model}:attempt{attempt}" + (f":format{revision}" if revision > 1 else ""))
    if created:
        run_evaluation(store, spec["adapter"](), saved, pause_seconds=spec["pause"], request_timeout=spec.get("timeout", 75))
    return next(r for r in store.evaluations(eid) if r["id"] == saved["id"])


def provider_failure(final, consecutive_failures):
    """The first error of an unfinished run, and whether the whole model should stop for now."""
    error = next((r.get("error") for r in final["results"] if r.get("error")), "incomplete")
    # A dropped connection or timeout is transient; quota, access and unknown errors are not.
    transient = "timed out" in error or "Could not reach" in error or error == "incomplete"
    return error, not transient or consecutive_failures >= 3


def rescore(store, reason, study=CROSS):
    """Re-grade saved replies after a grader fix. Sends no requests; notes each change on the run."""
    from datetime import datetime, timezone
    from .comparison import run_metrics
    changed_total = 0
    for entry in manifest(study)["combinations"]:
        tasks = {t["id"]: t for t in store.tasks(entry["experimentId"])}
        for saved in store.evaluations(entry["experimentId"]):
            if saved.get("study") != study.name or saved["status"] in ("queued", "running"):
                continue
            changed = 0
            for result in saved["results"]:
                if result["status"] not in ("correct", "incorrect", "unscorable") or result.get("providerStatus") == "incomplete":
                    continue
                status, answer, matches = score_answer(tasks[result["taskId"]], result["prediction"])
                if status != result["status"]:
                    result.update(status=status, parsedAnswer=answer, matchedMisconceptions=matches)
                    changed += 1
            if not changed:
                continue
            saved["summary"] = {name: sum(r["status"] == name for r in saved["results"])
                                for name in ("correct", "incorrect", "unscorable", "error")}
            saved["metrics"] = run_metrics(list(tasks.values()), saved["results"])
            saved.setdefault("rescoring", []).append(dict(at=datetime.now(timezone.utc).isoformat(), reason=reason, changed=changed))
            with store.connect() as db:
                db.execute("UPDATE evaluation_runs SET record=? WHERE id=? AND status NOT IN ('queued','running')",
                           (json.dumps(saved), saved["id"]))
            changed_total += changed
            print(f"{saved['model']}: {entry['family']}/{entry['questionType']}/{_level(entry)} {changed} grades changed")
    print(f"Rescored saved replies. {changed_total} grades changed. No requests sent.")


def build_report(store, study=CROSS):
    data = manifest(study)
    rows, totals, groups, mismatches = [], {}, {}, 0
    for entry in data["combinations"]:
        tasks = {t["id"]: t for t in store.tasks(entry["experimentId"])}
        answers = Counter(str(t["referenceAnswer"]).strip().casefold() for t in tasks.values())
        group = study.group(entry["family"], _level(entry))
        row = dict(family=entry["family"], questionType=entry["questionType"], difficulty=_level(entry), group=group,
                   experimentId=entry["experimentId"], tasks=len(tasks), majorityBaseline=max(answers.values()), models={})
        for model in REPORTED_MODELS:
            done = [r for r in study_runs(store, entry["experimentId"], model, study, entry["questionType"]) if r["status"] == "completed"]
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
            for bucket in (totals.setdefault(model, Counter()), groups.setdefault((group, model), Counter())):
                bucket.update(stats)
        rows.append(row)
    order = list(dict.fromkeys(row["group"] for row in rows)) if study.sweep else sorted({row["group"] for row in rows})
    baseline = dict(correct=sum(row["majorityBaseline"] for row in rows), tasks=sum(row["tasks"] for row in rows))
    return dict(study=study.name, title=study.title, groupLabel="By difficulty" if study.sweep else "By visual skill",
                baseline=baseline,
                manifestFingerprint=data["fingerprint"], tasksPerCombination=study.tasks, gradeMismatches=mismatches,
                notes=list(NOTES), rows=rows, totals={m: dict(totals[m]) for m in REPORTED_MODELS if m in totals},
                groups=[dict(group=g, model=m, **dict(groups[(g, m)])) for g in order for m in REPORTED_MODELS if (g, m) in groups])


def report(store, study=CROSS):
    body = build_report(store, study)
    study.report_path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    study.findings_path.write_text(markdown(body), encoding="utf-8")
    print(f"Wrote {study.report_path} and {study.findings_path}. Saved grades that changed on rescoring: {body['gradeMismatches']}.")
    return body


def _cell(stats):
    return f"{stats['correct']}/{stats['graded']}" + (f" ({stats['unscorable']} unscorable)" if stats["unscorable"] else "")


def markdown(body):
    names = list(body["totals"])
    sweep = body["groupLabel"] == "By difficulty"
    intro = ("Six question types at easy, medium and hard difficulty. Harder means more structure (nodes, cells, objects, rows) "
             "or a smaller visual margin (gauge and lab readings close to the threshold). " if sweep else
             "Every generator family and question type at medium difficulty. ")
    lines = [f"# {body['title']} ({body['study']})", "",
             intro + f"{body['tasksPerCombination']} frozen tasks per cell. "
             "Each model received the clean PNG, the question, its assumptions and the answer-format instruction. "
             "References come from the generators' independent checkers, not from any model. "
             "Cells show correct / graded. Unscorable replies and request errors are excluded from the denominator and listed.", "",
             "## Totals", "", "| Model | Correct / graded | Accuracy | Correct / attempted | Unscorable | Request errors | Attempted |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for model, t in body["totals"].items():
        accuracy = f"{100 * t['correct'] / t['graded']:.0f}%" if t["graded"] else "n/a"
        overall = f"{t['correct']}/{t['attempted']} ({100 * t['correct'] / t['attempted']:.0f}%)" if t["attempted"] else "n/a"
        lines.append(f"| `{model}` | {t['correct']}/{t['graded']} | {accuracy} | {overall} | {t.get('unscorable', 0)} | {t.get('error', 0)} | {t['attempted']} |")
    base = body["baseline"]
    lines += ["", f"Always giving the most common answer in each cell would score {base['correct']}/{base['tasks']} "
                  f"({100 * base['correct'] / base['tasks']:.0f}%). Correct / attempted counts every reply a model sent, so a model with many "
                  "unscorable replies (answers buried in reasoning or sentences) is not flattered by the graded-only figure."]
    lines += ["", f"## {body['groupLabel']}", "", "| | " + " | ".join(f"`{n}`" for n in names) + " |",
              "|---|" + "---:|" * len(names)]
    for group in dict.fromkeys(g["group"] for g in body["groups"]):
        cells = []
        for name in names:
            g = next((x for x in body["groups"] if x["group"] == group and x["model"] == name), None)
            cells.append(f"{g['correct']}/{g['graded']}" if g else "—")
        lines.append(f"| {group} | " + " | ".join(cells) + " |")
    lines += ["", "## By question type", "",
              "| Family | Question | " + ("Difficulty | " if sweep else "") + "Majority-answer baseline | "
              + " | ".join(f"`{n}`" for n in names) + " |",
              "|---|---|" + ("---|" if sweep else "") + "---:|" + "---:|" * len(names)]
    for row in body["rows"]:
        cells = [_cell(row["models"][n]) if n in row["models"] else "—" for n in names]
        level = f"{row['difficulty']} | " if sweep else ""
        lines.append(f"| {row['family']} | {row['questionType']} | {level}{row['majorityBaseline']}/{row['tasks']} | " + " | ".join(cells) + " |")
    lines += ["", "Small samples (four tasks per cell) show where to look, not stable rankings. "
              "Open a run in the app (experiment → Run details & task review) to see each image, raw reply and proof.", ""]
    lines += [f"Note: {note}" for note in body.get("notes", [])] + [""]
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
    names = list(body["totals"])
    parts = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
             f"<title>{escape(body['title'])} review</title><style>{REVIEW_STYLE}</style></head><body>",
             f"<h1>{escape(body['title'])} · offline review</h1>",
             f"<p>{len(body['rows'])} cells, {body['tasksPerCombination']} frozen tasks each. "
             "Look at the clean image first, then open <em>Reveal proof</em>. Model replies are the raw saved text.</p>"
             "<section><h2>Totals</h2><table><tr><th>Model</th><th>Correct / graded</th><th>Attempted</th></tr>"]
    for model, t in body["totals"].items():
        parts.append(f"<tr><td>{escape(model)}</td><td>{t['correct']}/{t['graded']}</td><td>{t['attempted']}</td></tr>")
    parts.append("</table></section>")
    for row in body["rows"]:
        runs = {m: next(r for r in store.evaluations(row["experimentId"]) if r["id"] == row["models"][m]["runId"])
                for m in names if m in row["models"]}
        level = f" · {escape(row['difficulty'])}" if body["groupLabel"] == "By difficulty" else ""
        parts.append(f"<section><h2>{escape(row['family'])} · {escape(row['questionType'])}{level}</h2>"
                     f"<p>{escape(row['group'])}. Majority-answer baseline {row['majorityBaseline']}/{row['tasks']}. "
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
    parser.add_argument("--study", choices=STUDIES, default="cross-family")
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--run", nargs="+", choices=MODEL_IDS, metavar="MODEL")
    parser.add_argument("--rescore", metavar="REASON", help="re-grade saved replies after a grader fix")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    study = STUDIES[args.study]
    store = Store(ROOT / "backend" / "data")
    if args.generate:
        generate(store, study)
    if args.verify and not verify(store, study):
        raise SystemExit(1)
    if args.plan:
        plan(store, MODEL_IDS, study)
    if args.run:
        run(store, args.run, study)
    if args.rescore:
        rescore(store, args.rescore, study)
    if args.report:
        report(store, study)


if __name__ == "__main__":
    main()
