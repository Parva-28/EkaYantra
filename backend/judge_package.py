"""Export and offline verification for the Controlled Network Benchmark."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from html import escape
from io import BytesIO
from pathlib import Path
import json
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from .comparison import CONTROLLED_MODE, hosted_pair_metrics, input_fingerprint, run_metrics
from .evaluation import SCORING_VERSION, answer_instruction, read_question_png, score_answer
from .families.networks import independent_bfs, networkx_reference


def clean_path(task):
    return f"images/{task['id']}.png"


def proof_path(task):
    return f"proofs/{task['id']}.png"


def write_benchmark_inputs(archive, store, tasks, *, question_only):
    entries = []
    for task in tasks:
        try:
            archive.writestr(clean_path(task), read_question_png(store, task))
        except OSError as error:
            raise ValueError(f"Clean image is missing or its SHA-256 changed: {task['id']}.") from error
        entry = {
            "taskId": task["id"], "image": clean_path(task), "imageSha256": task["imageSha256"],
            "question": task["question"],
        }
        if not question_only:
            entry.update(instructions=task["assumptions"], answerFormat=answer_instruction(task))
        entries.append(json.dumps(entry, ensure_ascii=False))
    archive.writestr("tasks.jsonl", "\n".join(entries) + "\n")


def recompute(report):
    """Verify run totals and pair counts using the saved raw answers."""
    experiment, tasks, runs = (report[key] for key in ("experiment", "tasks", "evaluations"))
    if experiment["mode"] != CONTROLLED_MODE or len(tasks) != experiment["taskCount"]:
        raise ValueError("This package does not contain a complete Controlled Network Benchmark.")
    if input_fingerprint(experiment, tasks) != experiment["inputFingerprint"]:
        raise ValueError("Frozen input fingerprint mismatch.")
    by_id = {task["id"]: task for task in tasks}
    if len(by_id) != len(tasks):
        raise ValueError("Duplicate task IDs in the answer key.")
    for task in tasks:
        evidence = task["answerVerification"]
        if not evidence["agreed"] or any(
            evidence[key]["reachable"] != (task["referenceAnswer"] == "Yes") for key in ("networkx", "bfs")
        ) or task["referenceAnswer"] not in ("Yes", "No"):
            raise ValueError(f"Answer key disagrees with verification evidence: {task['id']}.")
        expected = task["referenceAnswer"] == "Yes"
        graph = task["diagram"]
        if networkx_reference(graph)["reachable"] != expected or independent_bfs(graph)["reachable"] != expected:
            raise ValueError(f"Answer key disagrees with graph recomputation: {task['id']}.")
    totals = []
    for run in runs:
        if (run["experimentId"] != experiment["id"] or run["taskCount"] != len(tasks)
                or run["inputFingerprint"] != experiment["inputFingerprint"]):
            raise ValueError(f"Run {run['id']} belongs to different inputs.")
        if run["scoringVersion"] != SCORING_VERSION:
            raise ValueError(f"Unsupported scoring version for run {run['id']}.")
        counted = {key: 0 for key in ("correct", "incorrect", "unscorable", "error")}
        seen = set()
        rescored = []
        for result in run["results"]:
            task_id = result["taskId"]
            task = by_id.get(task_id)
            if not task or task_id in seen:
                raise ValueError(f"Unknown or duplicated task in run {run['id']}: {task_id}.")
            seen.add(task_id)
            for key, task_key in (("imageSha256", "imageSha256"), ("question", "question"), ("expectedAnswer", "referenceAnswer")):
                if result[key] != task[task_key]:
                    raise ValueError(f"Saved response metadata mismatch for task {task_id}: {key}.")
            raw = result.get("rawResponse")
            if result.get("providerStatus") == "incomplete" and isinstance(raw, str):
                status, answer = "unscorable", None
            elif isinstance(raw, str):
                status, answer, _ = score_answer(task, raw)
            elif result["status"] == "error" and result.get("error"):
                status, answer = "error", None
            else:
                raise ValueError(f"Missing raw response or request error for task {task_id}.")
            if status != result["status"] or answer != result.get("parsedAnswer"):
                raise ValueError(f"Grade mismatch for task {task_id} in run {run['id']}.")
            counted[status] += 1
            rescored.append(dict(result, status=status))
        metrics = run_metrics(tasks, rescored)
        # Earlier exports predate the failed-link breakdown.
        saved_metrics = dict(run["metrics"])
        saved_metrics.setdefault("failedLinks", metrics["failedLinks"])
        if metrics != saved_metrics or counted != run["summary"]:
            raise ValueError(f"Score totals mismatch for run {run['id']}.")
        statuses = {row["taskId"]: row["status"] for row in rescored}
        failure_sets = {}
        for task in tasks:
            variant = task["comparison"]["variant"]
            if variant in ("essential-failure", "backup-failure"):
                pair = failure_sets.setdefault(task["comparison"]["setIndex"], {})
                pair[variant] = statuses.get(task["id"])
        pairs = [(pair.get("essential-failure"), pair.get("backup-failure")) for pair in failure_sets.values()]
        matched = {"eligible": len(pairs), "scored": sum(all(s in ("correct", "incorrect") for s in pair) for pair in pairs),
                   "passed": pairs.count(("correct", "correct"))}
        totals.append({"id": run["id"], "provider": run["provider"], "model": run["model"],
                       **metrics, "matchedFailures": matched,
                       "responseInstruction": (run.get("requestSettings") or {}).get("responseInstruction"),
                       "requestSettings": run.get("requestSettings") or {}})
    return totals


PAIR_LABELS = {
    "layout": "Rearrangement", "criticalFailure": "Essential link failure", "backupRoute": "Backup route",
}

FAILED_GROUPS = (
    ("all", "All failed links"), ("essential", "Actual disconnections"), ("backup", "Surviving backups"),
)
VARIANT_LABELS = {
    "original": "Original", "rearranged": "Rearranged",
    "essential-failure": "Essential link failure", "backup-failure": "Backup route survives",
}
REPLY_LABELS = {"correct": "Correct", "incorrect": "Incorrect", "unscorable": "Unscorable",
                "error": "Request failed", "missing": "Missing response"}


def matched_score(row, model):
    return f"{row[model + 'Correct']}/{row['paired']}" if row["paired"] else "Unavailable"


def source_label(runs):
    if not runs:
        return "No saved runs"
    labels = {run["provider"] for run in runs}
    if labels == {"Mock provider"}:
        return "Test data · mock responses"
    if labels == {"Local llama.cpp"}:
        return "Real local model results"
    if labels == {"OpenRouter"}:
        return "Live OpenRouter results"
    return "Mixed sources · check each run's provider"


def count_line(run):
    accuracy = run["accuracy"]
    return (
        f"{accuracy['correct']}/{accuracy['graded']} correct "
        f"({accuracy['eligible']} tasks), {accuracy['incorrect']} incorrect, "
        f"{accuracy['unscorable']} unscorable, {accuracy['failed']} request failures, "
        f"{accuracy['missing']} missing"
    )


def local_protocol(run):
    instruction = run.get("responseInstruction")
    return f"Saved question followed by: {instruction}" if instruction else "Saved question alone"


def hosted_protocol(run):
    settings = run["requestSettings"]
    limit = settings.get("maxOutputTokens")
    instruction = run["responseInstruction"]
    parts = [f"Output ceiling {limit:,} tokens"] if limit else []
    if settings.get("reasoningEffort")=="none":
        parts.append("reasoning disabled on request")
    parts.append(f"Answer instruction: {instruction}" if instruction else "saved question alone")
    return " / ".join(parts)


def failure_lines(run):
    pair = run["matchedFailures"]
    yield (f"Both failed-link variants correct in the same set: {pair['passed']} passed, "
           f"{pair['scored']} scorable, {pair['eligible']} eligible")
    for key, label in (("all", "All failed links"), ("essential", "Disconnected (No)"), ("backup", "Backup survives (Yes)")):
        row = run["failedLinks"][key]
        yield (f"{label} · {row['correct']}/{row['graded']} graded correct, "
               f"{row['attempted']}/{row['eligible']} attempted")


def findings(report, totals):
    tasks, runs = report["tasks"], report["evaluations"]
    lines = ["# Controlled Network Benchmark findings", "", source_label(runs), "",
             f"{len(tasks)} frozen diagrams. A pair passes when both answers are correct.", ""]
    matched = hosted_pair_metrics(tasks, runs)
    if matched:
        lines.extend(("## Hosted comparison on identical inputs", "",
                      "| Subset | Jointly graded / eligible | Groq Qwen correct | Nemotron correct |",
                      "|---|---:|---:|---:|"))
        for label, row in [("All diagrams", matched), *((label, matched["failedLinks"][key]) for key, label in FAILED_GROUPS)]:
            lines.append(f"| {label} | {row['paired']}/{row['eligible']} | {matched_score(row, 'qwen')} | {matched_score(row, 'nemotron')} |")
        lines.extend(f"- [Set {row['setIndex'] + 1}, {VARIANT_LABELS[row['variant']]}](review.html#{row['taskId']}). "
                     f"{row['reason']}. Qwen: {REPLY_LABELS[row['qwenStatus']]}. Nemotron: {REPLY_LABELS[row['nemotronStatus']]}."
                     for row in matched["excluded"])
        lines.append("")
    for run in totals:
        lines.extend((f"## {run['model']} · {run['provider']}", "", count_line(run), ""))
        if run["provider"] == "Local llama.cpp":
            lines.extend((local_protocol(run), ""))
        elif run["provider"] in ("OpenRouter", "Google AI Studio", "Groq"):
            lines.extend((hosted_protocol(run), ""))
        lines.extend("- " + line for line in failure_lines(run))
        for key, label in PAIR_LABELS.items():
            pair = run["pairs"][key]
            lines.append(f"- {label} · {pair['passed']} passed, {pair['scored']} scorable, {pair['eligible']} eligible")
        lines.append("")

    by_task = {task["id"]: task for task in tasks}
    examples = [(run, row) for run in runs for row in run["results"] if row.get("rawResponse")]
    chosen = next(((run, row) for run, row in examples
                   if by_task[row["taskId"]]["comparison"]["variant"] == "backup-failure" and row["status"] == "incorrect"),
                  examples[0] if examples else None)
    task = by_task[chosen[1]["taskId"]] if chosen else tasks[0]
    comparison = task["comparison"]
    lines.extend((
        "## Inspect an example", "",
        f"Set {comparison['setIndex'] + 1}, {comparison['variant']}.",
        task["question"], "",
        f"Verified answer **{task['referenceAnswer']}**. {task['explanation']}", "",
    ))
    if chosen:
        run, row = chosen
        lines.extend((f"{run['model']} ({run['provider']}) was graded **{row['status']}**.",
                      "Raw reply " + json.dumps(row["rawResponse"], ensure_ascii=False), ""))
    lines.append(f"[Open the clean input and reveal its proof](review.html#{task['id']}).")
    return "\n".join(lines) + "\n"


def review_html(report, totals):
    experiment, tasks, runs = (report[key] for key in ("experiment", "tasks", "evaluations"))
    rows_by_run = [{row["taskId"]: row for row in run["results"]} for run in runs]
    parts = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Controlled Network Benchmark</title>
<style>
body{font:16px system-ui,sans-serif;background:#f7f5f0;color:#182330;margin:24px auto;padding:0 16px;max-width:1200px}
code,pre{overflow-wrap:anywhere;white-space:pre-wrap}section,article{border:1px solid #cbd8e6;background:#fffefb;border-radius:12px;padding:18px}
.score-scroll{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left}td,th{padding:8px;border-bottom:1px solid #cbd8e6}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:14px}
h1{font-size:clamp(28px,4vw,34px);letter-spacing:-.04em}a,summary{color:#315b85}a:focus-visible,summary:focus-visible{outline:3px solid #315b85}img{width:100%;height:auto}summary{padding:8px}details{padding:8px;background:#eaf4fb}summary{cursor:pointer;font-weight:600}
</style>
<h1>Controlled Network Benchmark</h1>
<section><h2>Can AI distinguish an outage from a surviving route?</h2>
<p>During an infrastructure incident, an engineer reads a network diagram to decide whether a service remains reachable after a link fails. A false Yes can hide an outage. A false No can cause unnecessary repair or escalation.</p>
<p>EkaYantra generates related synthetic diagrams and questions. NetworkX and a separately implemented BFS must agree on each answer before the task is saved. The evaluated model receives the clean image and question.</p>
<p>Each set controls an original network, a rearranged layout, an essential-link failure and a failure with a surviving backup route. Always answering Yes gets 75% overall on the four-set benchmark and 50% on its balanced failed-link subset. Inspect the paired scores and individual proofs below.</p></section>""",
        f"<p><strong>{escape(source_label(runs))}</strong></p>",
        f"<p>Seed <code>{escape(experiment['seed'])}</code> · Frozen inputs SHA-256 <code>{escape(experiment['inputFingerprint'])}</code></p>",
        '<p><a href="findings.md">Findings and example</a></p>',
        "<p>A pair passes when the original and variant answers are both correct.</p>",
    ]
    matched = hosted_pair_metrics(tasks, runs)
    if matched:
        parts.append('<section id="hosted-match"><h2>Hosted comparison on identical inputs</h2>'
                     '<p>Only jointly graded replies with matching clean image hashes and prompt text count here. '
                     'Provider settings are listed with each run.</p>'
                     '<div class="score-scroll"><table><thead><tr><th scope="col">Subset</th>'
                     '<th scope="col">Jointly graded / eligible</th><th scope="col">Groq Qwen correct</th>'
                     '<th scope="col">Nemotron correct</th></tr></thead><tbody>')
        for label, row in [("All diagrams", matched), *((label, matched["failedLinks"][key]) for key, label in FAILED_GROUPS)]:
            parts.append(f"<tr><th scope='row'>{label}</th><td>{row['paired']}/{row['eligible']}</td>"
                         f"<td>{matched_score(row, 'qwen')}</td><td>{matched_score(row, 'nemotron')}</td></tr>")
        parts.append("</tbody></table></div>")
        if matched["excluded"]:
            parts.append("<h3>Excluded from the matched score</h3><ul>")
            for row in matched["excluded"]:
                parts.append(f"<li><a href='#{escape(row['taskId'])}'>Set {row['setIndex'] + 1}, {VARIANT_LABELS[row['variant']]}</a>. "
                             f"{row['reason']}. Qwen: {REPLY_LABELS[row['qwenStatus']]}. Nemotron: {REPLY_LABELS[row['nemotronStatus']]}.</li>")
            parts.append("</ul>")
        parts.append("</section>")
    for run in totals:
        parts.append(f"<section><h2>{escape(run['model'])} · {escape(run['provider'])}</h2><p>{count_line(run)}</p><ul>")
        for key, label in PAIR_LABELS.items():
            pair = run["pairs"][key]
            parts.append(f"<li>{label} · {pair['passed']} passed / {pair['scored']} scorable / {pair['eligible']} eligible</li>")
        if run["provider"] == "Local llama.cpp":
            parts.append(f"<li>{escape(local_protocol(run))}</li>")
        elif run["provider"] in ("OpenRouter", "Google AI Studio", "Groq"):
            parts.append(f"<li>{escape(hosted_protocol(run))}</li>")
        parts.extend(f"<li>{line}</li>" for line in failure_lines(run))
        parts.append("</ul></section>")
    current = None
    for task in tasks:
        comparison = task["comparison"]
        if comparison["setIndex"] != current:
            if current is not None:
                parts.append("</div>")
            current = comparison["setIndex"]
            parts.append(f"<h2>Set {current + 1}</h2><p><code>{escape(comparison['setSeed'])}</code></p><div class='grid'>")
        parts.append(f"<article id='{escape(task['id'])}'><h3>{VARIANT_LABELS[comparison['variant']]}</h3>"
                     f"<p>{escape(task['question'])}</p><img src='{clean_path(task)}' alt='Clean input diagram'>")
        for run, rows in zip(runs, rows_by_run, strict=True):
            result = rows.get(task["id"])
            parts.append(f"<p><strong>{escape(run['model'])}</strong> · {escape(run['provider'])}</p>")
            if result:
                status = "Request failed" if result["status"] == "error" else result["status"].capitalize()
                output = result.get("rawResponse") or result.get("error") or "No answer text"
                parts.append(f"<p>{status}</p><pre>{escape(output)}</pre>")
            else:
                parts.append("<p>Missing response</p>")
        parts.append(f"<details><summary>Reveal proof</summary><img loading='lazy' src='{proof_path(task)}' alt='Verified network proof'>"
                     f"<p><strong>Verified answer {escape(task['referenceAnswer'])}</strong></p><p>{escape(task['explanation'])}</p></details>"
                     f"<p>Clean image SHA-256 <code>{escape(task['imageSha256'])}</code></p></article>")
    return "\n".join(parts + ["</div></html>"])


def route_review_html(investigations):
    """Render real route runs with their exact input and the first useful failure."""
    parts = []
    for run in investigations:
        if run["kind"] != "route" or not run["model"].startswith("local/"):
            continue
        attempted = [item for item in run["items"] if item.get("result")]
        yes_cases = [item for item in attempted if item["result"].get("verdict")=="Yes" and item["result"]["status"]=="correct"]
        valid = sum(item["result"].get("routeStatus")=="valid" for item in yes_cases)
        missing = sum(item["result"].get("routeStatus")=="missing" for item in yes_cases)
        parts.append(f"<section><h2>Route check &middot; {escape(run['model'])}</h2>"
                     f"<p>{len(attempted)}/{len(run['items'])} attempted. {valid}/{len(yes_cases)} correct Yes verdicts included a valid route. "
                     f"{missing} omitted a route.</p>")
        example = next((item for item in yes_cases if item["result"].get("invalidHop")), None) or next(
            (item for item in attempted if item["result"].get("invalidHop")),None)
        if example is None:
            example = next((item for item in attempted if item["result"].get("routeStatus") in ("invalid","malformed","missing")), None)
        if example:
            index = run["items"].index(example)
            item_path = f"investigations/{run['id']}/{index}"
            result = example["result"]
            parts.append(f"<p>Verified verdict {escape(example['task']['referenceAnswer'])} &middot; Model verdict {escape(result.get('verdict') or 'Unavailable')}</p>"
                         f"<pre>{escape(result.get('rawResponse') or '')}</pre><p>{escape(result.get('explanation') or '')}</p>"
                         f"<div class='grid'><figure><img src='{item_path}.png' alt='Clean route-check input'><figcaption>Clean input</figcaption></figure>"
                         f"<figure><img src='{item_path}-route.png' alt='Route-check annotation'><figcaption>Model route and invalid-hop annotation</figcaption></figure></div>"
                         f"<details><summary>Reveal verified proof</summary><img src='{proof_path(example['task'])}' alt='Verified proof'>"
                         f"<p>{escape(example['task']['explanation'])}</p></details>")
        parts.append("</section>")
    return "\n".join(parts)


def make_judge_package(store, report, *, include_submission=True):
    totals = recompute(report)
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        submission = Path(__file__).resolve().parent.parent / "submission"
        for filename in ("PROBLEM-AND-SOLUTION.md","REQUIREMENTS-AUDIT.md","requirement-evidence.json"):
            source = submission / filename
            if include_submission and source.is_file():
                archive.writestr(filename,source.read_bytes())
        write_benchmark_inputs(archive, store, report["tasks"], question_only=True)
        proofs = {}
        for task in report["tasks"]:
            try:
                png = (store.images / (task["id"] + ".explanation.png")).read_bytes()
            except OSError as error:
                raise ValueError(f"Proof image is unavailable: {task['id']}.") from error
            path = proof_path(task)
            archive.writestr(path, png)
            proofs[path] = sha256(png).hexdigest()
        archive.writestr("proof-hashes.json", json.dumps(proofs, indent=2))
        archive.writestr("results.json", json.dumps(report, ensure_ascii=False, indent=2))
        from . import judge_evidence, reproducibility
        experiment, tasks = report["experiment"], report["tasks"]
        records = judge_evidence.verification_records(tasks)
        archive.writestr("verification.json", json.dumps(records, ensure_ascii=False, indent=2))
        archive.writestr("manifest.json", json.dumps(judge_evidence.manifest(
            experiment, tasks, proofs, clean_path, proof_path, reproducibility.manifest_match(experiment, tasks)), ensure_ascii=False, indent=2))
        repro = reproducibility.latest(store, experiment["id"])
        if repro:
            archive.writestr("reproducibility.json", json.dumps(repro, ensure_ascii=False, indent=2))
        featured = judge_evidence.featured_task(tasks, report["evaluations"])
        archive.writestr("task.html", judge_evidence.walkthrough_html(
            experiment, featured, report["evaluations"], next(r for r in records if r["taskId"] == featured["id"]),
            repro, clean_path(featured), proof_path(featured)))
        matched = hosted_pair_metrics(report["tasks"], report["evaluations"])
        if matched:
            archive.writestr("matched-hosted.json", json.dumps(matched, indent=2))
        archive.writestr("findings.md", findings(report, totals))
        from .challenge import challenge_html
        from .investigations import runs
        archive.writestr("challenge.html", challenge_html(store, report))
        from .investigations import neutral, route_image
        saved_investigations = runs(store,report["experiment"]["id"])
        for run in saved_investigations:
            for index, item in enumerate(run["items"]):
                png = read_question_png(store,item["task"])
                if item["condition"]=="hidden":
                    png=neutral(png)
                archive.writestr(f"investigations/{run['id']}/{index}.png",png)
                if run["kind"]=="route" and item.get("result"):
                    archive.writestr(f"investigations/{run['id']}/{index}-route.png",route_image(store,item))
        archive.writestr("investigations.json", json.dumps(saved_investigations,ensure_ascii=False,indent=2))
        review = review_html(report, totals).replace("</body>", '<p><a href="challenge.html">Try the judge’s challenge</a></p></body>')
        if 'href="challenge.html"' not in review:
            review = review.replace("</html>", '<p><a href="challenge.html">Try the judge’s challenge</a></p></html>')
        review=review.replace("<h1>Controlled Network Benchmark</h1>", '<h1>Controlled Network Benchmark</h1><p><a href="challenge.html">Try the judge’s challenge</a></p>')
        repro_line = ""
        if repro:
            c = repro.get("counts", {})
            repro_line = (f' · Reproducibility <strong>{escape(repro["status"])}</strong>: clean image pixels {c.get("pixelsMatched", c.get("imagesMatched", 0))} of {c.get("expectedTasks", 0)}, '
                          f'PNG bytes {c.get("imagesMatched", 0)} of {c.get("expectedTasks", 0)}, '
                          f'task records {c.get("tasksMatched", 0)} of {c.get("expectedTasks", 0)} (<a href="reproducibility.json">report</a>)')
        review=review.replace("<h1>Controlled Network Benchmark</h1>", '<h1>Controlled Network Benchmark</h1>'
            f'<p><a href="task.html"><strong>Follow one task end to end</strong></a> · <a href="manifest.json">Frozen manifest</a> · '
            f'<a href="verification.json">Solver evidence</a>{repro_line}</p>', 1)
        if include_submission and (submission / "PROBLEM-AND-SOLUTION.md").is_file():
            review=review.replace("<h1>Controlled Network Benchmark</h1>", '<h1>Controlled Network Benchmark</h1><p><a href="PROBLEM-AND-SOLUTION.md">Problem and solution</a> · <a href="REQUIREMENTS-AUDIT.md">Requirements audit</a></p>')
        route_review = route_review_html(saved_investigations)
        if route_review:
            review = review.replace("<h1>Controlled Network Benchmark</h1>", "<h1>Controlled Network Benchmark</h1>"+route_review,1)
        archive.writestr("review.html", review)
        archive.writestr("README.md", f"""# Review this benchmark

Extract the ZIP. Open review.html in a browser and use Reveal proof beneath a
diagram to inspect the answer and route. task.html follows one task from the
clean input through the verified answer, both solvers and every saved reply.

| File | What it holds |
|---|---|
| review.html, task.html, challenge.html | Offline pages, relative links only |
| images/, proofs/ | Clean model inputs and reviewer proofs, named by task ID |
| manifest.json | Seed, configuration, generator version, task identities, clean and proof SHA-256 |
| verification.json | Primary solver route and independent search result for every task |
| reproducibility.json | Latest regeneration check: counts, timestamp, per-task results and full hashes |
| results.json | Answer key, graphs, saved model runs, raw replies and grades |
| tasks.jsonl | Clean inputs only (image and question), for running an external evaluation |
| findings.md | Saved scores and what the sample supports |

From the EkaYantra project folder run the verifier against this ZIP or its extracted folder:

    python -m backend.judge_package PATH_TO_JUDGE_PACKAGE.zip

A successful run starts with:

    Verified {len(tasks)} clean images and {len(tasks)} proof images.
    Manifest, solver evidence and reproducibility report agree with results.json.

It then recomputes every saved grade per model. It exits with an error if an image,
hash, solver answer, grade or stored total differs. It makes no provider requests.
""")
    return buffer.getvalue()


@contextmanager
def evidence_files(package):
    if isinstance(package, (str, Path)) and Path(package).is_dir():
        root = Path(package).resolve()

        def read(name):
            path = (root / name).resolve()
            if not path.is_relative_to(root):
                raise ValueError(f"Evidence path is outside the extracted package: {name}.")
            return path.read_bytes()

        yield [path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()], read
    else:
        with ZipFile(package) as archive:
            yield archive.namelist(), archive.read


def verify_package(filename):
    with evidence_files(filename) as (names, read):
        if len(names) != len(set(names)):
            raise ValueError("Duplicate files in the package.")
        report = json.loads(read("results.json"))
        tasks = report["tasks"]
        inputs = [json.loads(line) for line in read("tasks.jsonl").splitlines()]
        if len(tasks) != len(inputs):
            raise ValueError("The clean input list and answer key have different lengths.")
        for task, entry in zip(tasks, inputs, strict=True):
            expected = {"taskId": task["id"], "image": clean_path(task),
                        "imageSha256": task["imageSha256"], "question": task["question"]}
            if entry != expected:
                raise ValueError(f"Clean input metadata mismatch for task {task['id']}.")
            if sha256(read(entry["image"])).hexdigest() != entry["imageSha256"]:
                raise ValueError(f"Clean image SHA-256 mismatch: {entry['image']}.")
        proofs = json.loads(read("proof-hashes.json"))
        if set(proofs) != {proof_path(task) for task in tasks}:
            raise ValueError("Proof image manifest does not match the answer key.")
        for path, checksum in proofs.items():
            if sha256(read(path)).hexdigest() != checksum:
                raise ValueError(f"Proof image SHA-256 mismatch: {path}.")
        if "investigations.json" in names:
            from .investigations import verdict, route_grade, ROUTE_SCORER
            for run in json.loads(read("investigations.json")):
                for index, item in enumerate(run["items"]):
                    path=f"investigations/{run['id']}/{index}.png"
                    if sha256(read(path)).hexdigest()!=item["imageSha256"]:
                        raise ValueError(f"Investigation input hash mismatch: {path}")
                    result=item.get("result")
                    if not result or result["status"]=="error":
                        continue
                    if run["kind"]=="route":
                        version = item["scoringVersion"]
                        checked=route_grade(item["task"],result["rawResponse"],scoring_version=version)
                        if checked["routeStatus"]!=result["routeStatus"]:
                            raise ValueError("Route score mismatch.")
                        status=checked["status"]
                        if result.get("providerStatus")=="incomplete" and (version!=ROUTE_SCORER or checked["verdict"] is None):
                            status="unscorable"
                    elif result.get("providerStatus")=="incomplete":
                        status="unscorable"
                    else:
                        answer,state=verdict(result["rawResponse"])
                        status=("correct" if answer==item["task"]["referenceAnswer"] else "incorrect") if state=="scorable" else state
                    if status!=result["status"]:
                        raise ValueError("Investigation score mismatch.")
        totals = recompute(report)
        from .judge_evidence import verify_extras
        verify_extras(names, read, report, clean_path, proof_path)
        if "matched-hosted.json" in names and json.loads(read("matched-hosted.json")) != hosted_pair_metrics(tasks, report["evaluations"]):
            raise ValueError("Matched hosted coverage or score mismatch.")
        return len(tasks), totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", help="Exported judge ZIP or extracted evidence directory")
    args = parser.parse_args()
    try:
        number, totals = verify_package(args.package)
    except (BadZipFile, OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Verification failed: {error}\n")
    print(f"Verified {number} clean images and {number} proof images.")
    print("Manifest, solver evidence and reproducibility report agree with results.json.")
    for run in totals:
        print(f"{run['model']} ({run['provider']}): {count_line(run)}.")
        for line in failure_lines(run):
            print("  " + line)
        for key, label in PAIR_LABELS.items():
            pair = run["pairs"][key]
            print(f"  {label}: {pair['passed']} passed, {pair['scored']} scorable, {pair['eligible']} eligible.")


if __name__ == "__main__":
    main()
