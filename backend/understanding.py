"""Understanding study: does a model's answer follow the image, or only look right?

Every frozen cross-family task is redrawn by its own family's renderer (backend/views.py). A redraw
either keeps the facts (axes swapped, table transposed, layout rearranged) or changes one visible
fact (a link goes down, a bar swaps value, the water rises). Both verifiers check every redraw and
its answer key comes from them. A model understands a task only if it answers the original and
every redraw correctly. Two controls sit beside it: the same original asked again (the noise
floor) and, for families whose facts can be written down, the same question with the data as text
and no image (does the model fail at seeing or at reasoning?).

    python -m backend.understanding --generate              # save redraws as tasks, write the manifest
    python -m backend.understanding --verify                # rebuild every redraw and compare PNG hashes
    python -m backend.understanding --plan                  # requests still needed per model and part
    python -m backend.understanding --run MODEL [--part redraws repeat text] [--only FAMILY ...]
    python -m backend.understanding --report                # scorecard JSON and findings markdown
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import time

from .cross_family import CROSS, MAX_ATTEMPTS, MODEL_IDS, REPORTED_MODELS, evaluate_experiment, manifest as cross_manifest
from .cross_family import models, provider_failure, study_runs
from .evaluation import normalize_answer
from .service import generate_experiment
from .storage import Store
from .text_inputs import TEXT_ONLY, supports
from .views import REDRAW_MODE, redraw_entries, verified_answer

ROOT = Path(__file__).resolve().parent.parent
STUDY = "understanding-v1"
PARTS = ("redraws", "repeat", "text")
MANIFEST = ROOT / "benchmarks" / f"{STUDY}.json"
REPORT = ROOT / "submission" / "understanding-results.json"
FINDINGS = ROOT / "submission" / "UNDERSTANDING-FINDINGS.md"
ATTEMPTED = ("correct", "incorrect", "unscorable")
GRADED = ("correct", "incorrect")


def part_study(part):
    return STUDY if part == "redraws" else f"{STUDY}:{part}"


def generate(store):
    entries = []
    for source in cross_manifest(CROSS)["combinations"]:
        family, kind, eid = source["family"], source["questionType"], source["experimentId"]
        config = dict(mode=REDRAW_MODE, family=family, questionType=kind, difficulty="medium",
                      taskCount=len(source["imageSha256"]), seed=f"{STUDY}-{family}-{kind}", sourceExperimentId=eid,
                      name=f"Understanding study · redraws · {family} · {kind}")
        record = generate_experiment(store, config, f"{STUDY}:{family}:{kind}")
        redraws = [dict(taskId=t["id"], imageSha256=t["imageSha256"], answer=t["referenceAnswer"],
                        **{k: t["redraw"][k] for k in ("originalTaskId", "view", "label", "sameAnswer")})
                   for t in store.tasks(record["id"])]
        entries.append(dict(family=family, questionType=kind, sourceExperimentId=eid, redrawExperimentId=record["id"],
                            redraws=redraws))
        print(f"{family:18} {kind:20} {len(redraws):2} redraws ({sum(not r['sameAnswer'] for r in redraws)} change the answer)")
    key = [[e["family"], e["questionType"], [[r["view"], r["imageSha256"], r["answer"]] for r in e["redraws"]]] for e in entries]
    body = dict(study=STUDY, source=CROSS.name, combinations=entries,
                fingerprint=sha256(json.dumps(key).encode()).hexdigest())
    MANIFEST.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    total = sum(len(e["redraws"]) for e in entries)
    print(f"{len(entries)} question types, {total} redraws. Manifest: {MANIFEST}")


def manifest():
    if not MANIFEST.is_file():
        raise SystemExit("Run --generate first.")
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def verify(store):
    """Rebuild every redraw from its saved original and confirm the same spec, answer and PNG."""
    from io import BytesIO
    from .rendering import render_question
    problems = []
    for entry in manifest()["combinations"]:
        saved = {t["id"]: t for t in store.tasks(entry["redrawExperimentId"])}
        rebuilt = redraw_entries(store.tasks(entry["sourceExperimentId"]))
        if len(rebuilt) != len(entry["redraws"]):
            problems.append(f"{entry['family']}/{entry['questionType']}: {len(rebuilt)} redraws rebuilt, {len(entry['redraws'])} saved")
            continue
        for (spec, link), row in zip(rebuilt, entry["redraws"]):
            task = saved[row["taskId"]]
            buffer = BytesIO()
            buffer.name = "redraw.png"
            render_question(spec, buffer)
            # Re-solve the rebuilt spec: the saved task, the manifest and both solvers must give one answer.
            answer = verified_answer(spec)
            same_answer = answer is not None and \
                answer.casefold() == str(row["answer"]).casefold() == str(task["referenceAnswer"]).casefold()
            if (link["view"], link["originalTaskId"]) != (row["view"], row["originalTaskId"]) or task["diagram"] != spec \
                    or not same_answer or sha256(buffer.getvalue()).hexdigest() != row["imageSha256"]:
                problems.append(f"{entry['family']}/{entry['questionType']}: redraw {row['view']} of {row['originalTaskId'][:8]} differs")
    print("\n".join(problems) or "Every redraw rebuilds from its original with the same data, answer and PNG hash.")
    return not problems


def _targets(part, only=None):
    for entry in manifest()["combinations"]:
        if only and entry["family"] not in only:
            continue
        if part == "text" and not supports(entry["family"]):
            continue
        eid = entry["redrawExperimentId"] if part == "redraws" else entry["sourceExperimentId"]
        yield entry, eid


def _runs(store, eid, model, part, kind):
    return study_runs(store, eid, model, _Named(part_study(part)), kind)


class _Named:
    """study_runs only reads .name from a study."""
    def __init__(self, name):
        self.name = name


def plan(store, selected, parts=PARTS, only=None):
    for model in selected:
        for part in parts:
            pending = [(entry, eid) for entry, eid in _targets(part, only)
                       if not any(r["status"] == "completed" for r in _runs(store, eid, model, part, entry["questionType"]))]
            requests = sum(len(store.experiment(eid)["taskIds"]) for _, eid in pending)
            print(f"{model} · {part}: {len(pending)} experiments pending, up to {requests} requests.")


def run(store, model, parts=PARTS, only=None):
    spec = models()[model]
    if spec["adapter"] is None:
        print(f"{model}: skipped. {spec.get('skip_reason', 'Credential missing.')}")
        return
    sent_any = False
    failures = 0
    for part in parts:
        extra = {"inputMode": TEXT_ONLY} if part == "text" else None
        for entry, eid in _targets(part, only):
            kind = entry["questionType"]
            label = f"{part} · {entry['family']}/{kind}"
            previous = _runs(store, eid, model, part, kind)
            if any(r["status"] == "completed" for r in previous):
                continue
            if len(previous) >= MAX_ATTEMPTS:
                print(f"{model}: {label} reached {MAX_ATTEMPTS} attempts, skipped.")
                continue
            if sent_any:
                time.sleep(spec["pause"])
            sent_any = True
            final = evaluate_experiment(store, spec, model, eid, part_study(part), kind, len(previous) + 1, extra)
            print(f"{model}: {label} {final['status']} {final['summary']}", flush=True)
            if final["status"] == "completed":
                failures = 0
                continue
            failures += 1
            error, stop = provider_failure(final, failures)
            if stop:
                print(f"{model}: stopped after a provider error. {error} Re-run later to continue.", flush=True)
                return
            print(f"{model}: {error} Continuing; the failed set is retried in a later pass.", flush=True)


# ---------- scoring ----------

def _latest(store, eid, model, part, kind):
    done = [r for r in _runs(store, eid, model, part, kind) if r["status"] == "completed"]
    return {r["taskId"]: r for r in done[0]["results"]} if done else None


def _original_results(store, eid, model, kind):
    done = [r for r in study_runs(store, eid, model, CROSS, kind) if r["status"] == "completed"]
    return {r["taskId"]: r for r in done[0]["results"]} if done else None


def _answer(kind, result):
    if result is None or result["status"] not in ATTEMPTED:
        return None
    parsed = result.get("parsedAnswer")
    if parsed is None:
        parsed = normalize_answer(kind, result.get("prediction") or "")
    return parsed


def wilson(successes, total, z=1.96):
    """95% Wilson score interval, as fractions."""
    if not total:
        return None
    p = successes / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    spread = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return [round(max(0.0, centre - spread), 3), round(min(1.0, centre + spread), 3)]


def _rate(numerator, denominator):
    return dict(n=numerator, of=denominator, rate=round(numerator / denominator, 3) if denominator else None,
                ci=wilson(numerator, denominator))


def score_model(store, model, data):
    """Per-model scorecard. Only tasks whose original and every redraw were attempted count."""
    tasks = understood = original_right = 0
    keep = Counter()
    change = Counter()
    noise = Counter()
    text = Counter()
    cells = defaultdict(Counter)
    families = defaultdict(Counter)
    coverage = Counter()
    for entry in data["combinations"]:
        kind, family = entry["questionType"], entry["family"]
        originals = _original_results(store, entry["sourceExperimentId"], model, kind)
        redrawn = _latest(store, entry["redrawExperimentId"], model, "redraws", kind)
        repeat = _latest(store, entry["sourceExperimentId"], model, "repeat", kind)
        as_text = _latest(store, entry["sourceExperimentId"], model, "text", kind)
        by_original = defaultdict(list)
        for row in entry["redraws"]:
            by_original[row["originalTaskId"]].append(row)
        for original_id, rows in by_original.items():
            coverage["tasks"] += 1
            first = originals.get(original_id) if originals else None
            # Noise compares two gradable answers; a reply that was unscorable once is a format slip, not a changed answer.
            if repeat and first and first["status"] in GRADED and repeat.get(original_id, {}).get("status") in GRADED:
                noise["pairs"] += 1
                noise["changed"] += _answer(kind, first) != _answer(kind, repeat[original_id])
            if as_text and first and first["status"] in ("correct", "incorrect") \
                    and as_text.get(original_id, {}).get("status") in ("correct", "incorrect", "unscorable"):
                seen, read = first["status"] == "correct", as_text[original_id]["status"] == "correct"
                bucket = {(True, True): "both", (False, True): "misread", (True, False): "imageOnly",
                          (False, False): "neither"}[(seen, read)]
                text[bucket] += 1
                families[family][bucket] += 1
            if not first or first["status"] not in ATTEMPTED or not redrawn:
                continue
            replies = [redrawn.get(row["taskId"]) for row in rows]
            if any(r is None or r["status"] not in ATTEMPTED for r in replies):
                continue
            coverage["scored"] += 1
            tasks += 1
            right = first["status"] == "correct"
            original_right += right
            understood += right and all(r["status"] == "correct" for r in replies)
            for row, reply in zip(rows, replies):
                if not right:
                    continue
                bucket = keep if row["sameAnswer"] else change
                bucket["n"] += 1
                bucket["right"] += reply["status"] == "correct"
                if row["sameAnswer"]:
                    bucket["changedAnswer"] += _answer(kind, reply) != _answer(kind, first)
                else:
                    bucket["repeatedOld"] += _answer(kind, reply) == _answer(kind, first)
                cell = cells[f"{family}|{row['label']}"]
                cell["n"] += 1
                cell["right"] += reply["status"] == "correct"
                cell["same"] = row["sameAnswer"]
    return dict(
        model=model, tasks=tasks, coverage=dict(coverage),
        accuracy=_rate(original_right, tasks), understanding=_rate(understood, tasks),
        keptAnswer=_rate(keep["right"], keep["n"]), keptAnswerChanged=_rate(keep["changedAnswer"], keep["n"]),
        followedChange=_rate(change["right"], change["n"]), repeatedOldAnswer=_rate(change["repeatedOld"], change["n"]),
        noiseFloor=_rate(noise["changed"], noise["pairs"]),
        seeOrReason=dict(text, total=sum(text.values())) if text else None,
        seeOrReasonByFamily={f: dict(c) for f, c in sorted(families.items())},
        cells={key: dict(n=c["n"], right=c["right"], sameAnswer=bool(c["same"])) for key, c in sorted(cells.items())},
    )


def build_report(store):
    data = manifest()
    scored = [score_model(store, model, data) for model in REPORTED_MODELS]
    scored = [s for s in scored if s["tasks"] or s["noiseFloor"]["of"] or s["seeOrReason"]]
    views = Counter()
    for entry in data["combinations"]:
        for row in entry["redraws"]:
            views["same" if row["sameAnswer"] else "change"] += 1
    return dict(study=STUDY, source=CROSS.name, manifestFingerprint=data["fingerprint"],
                questionTypes=len(data["combinations"]),
                originals=len({r["originalTaskId"] for e in data["combinations"] for r in e["redraws"]}),
                redraws=dict(total=sum(views.values()), sameAnswer=views["same"], changedAnswer=views["change"]),
                textFamilies=sorted({e["family"] for e in data["combinations"] if supports(e["family"])}),
                models=scored)


def _pct(rate):
    if not rate or rate["rate"] is None:
        return "n/a"
    low, high = rate["ci"]
    return f"{100 * rate['rate']:.0f}% ({rate['n']}/{rate['of']}; 95% CI {100 * low:.0f}–{100 * high:.0f}%)"


def markdown(body):
    lines = [f"# Understanding study ({body['study']})", "",
             f"{body['originals']} frozen cross-family tasks across {body['questionTypes']} question types, each redrawn by its own "
             f"family renderer: {body['redraws']['total']} redraws, {body['redraws']['sameAnswer']} that keep the facts and "
             f"{body['redraws']['changedAnswer']} that change one visible fact and therefore the answer. Both verifiers check every "
             "redraw, and its answer key comes from them, never from a model.", "",
             "**Understanding** counts a task only when the model answers the original and every redraw of it correctly. "
             "**Accuracy** is the usual score on the same originals. The **noise floor** is how often the model's answer changes "
             "when the identical image is asked again. **Kept answer** is the share of fact-keeping redraws still answered "
             "correctly after a correct original; **followed change** is the same for fact-changing redraws, and "
             "**repeated old answer** counts replies that ignored the change.", "",
             "## Accuracy against understanding", "",
             "| Model | Tasks scored | Accuracy | Understanding | Kept answer | Followed change | Repeated old answer | Noise floor |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for m in body["models"]:
        lines.append(f"| `{m['model']}` | {m['tasks']} | {_pct(m['accuracy'])} | {_pct(m['understanding'])} | {_pct(m['keptAnswer'])} "
                     f"| {_pct(m['followedChange'])} | {_pct(m['repeatedOldAnswer'])} | {_pct(m['noiseFloor'])} |")
    lines += ["", "## Seeing or reasoning", "",
              "For " + ", ".join(body["textFamilies"]) + ", the same question was also asked with the image's data written as "
              "text and no image. *Misread* means right from the text but wrong from the image: the reasoning was there, the "
              "reading was not. *Neither* means wrong both ways.", "",
              "| Model | Both right | Misread the image | Right only with the image | Wrong both ways |", "|---|---:|---:|---:|---:|"]
    for m in body["models"]:
        s = m["seeOrReason"]
        if s:
            lines.append(f"| `{m['model']}` | {s.get('both', 0)} | {s.get('misread', 0)} | {s.get('imageOnly', 0)} | {s.get('neither', 0)} |")
    lines += ["", "## Which redraws break which models", "",
              "Each cell: redraws answered correctly / redraws whose original was answered correctly.", ""]
    names = [m["model"] for m in body["models"]]
    keys = sorted({k for m in body["models"] for k in m["cells"]})
    lines += ["| Family · redraw | Answer | " + " | ".join(f"`{n}`" for n in names) + " |", "|---|---|" + "---:|" * len(names)]
    for key in keys:
        family, label = key.split("|")
        same = next(m["cells"][key]["sameAnswer"] for m in body["models"] if key in m["cells"])
        cells = []
        for m in body["models"]:
            c = m["cells"].get(key)
            cells.append(f"{c['right']}/{c['n']}" if c else "—")
        lines.append(f"| {family} · {label} | {'kept' if same else 'changes'} | " + " | ".join(cells) + " |")
    lines += ["", "Small samples: four originals per question type. Intervals are 95% Wilson intervals on the counts shown. "
              "Open any redraw experiment in the app to see each image, raw reply and proof.", ""]
    return "\n".join(lines)


def report(store):
    body = build_report(store)
    REPORT.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    FINDINGS.write_text(markdown(body), encoding="utf-8")
    print(f"Wrote {REPORT} and {FINDINGS}.")
    for m in body["models"]:
        print(f"{m['model']}: accuracy {_pct(m['accuracy'])}, understanding {_pct(m['understanding'])}, noise {_pct(m['noiseFloor'])}")
    return body


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--run", choices=MODEL_IDS, metavar="MODEL")
    parser.add_argument("--part", nargs="+", choices=PARTS, default=list(PARTS))
    parser.add_argument("--only", nargs="+", metavar="FAMILY", help="limit to these families")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    store = Store(ROOT / "backend" / "data")
    if args.generate:
        generate(store)
    if args.verify and not verify(store):
        raise SystemExit(1)
    if args.plan:
        plan(store, REPORTED_MODELS, args.part, args.only)
    if args.run:
        run(store, args.run, args.part, args.only)
    if args.report:
        report(store)


if __name__ == "__main__":
    main()
