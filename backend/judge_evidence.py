"""Evidence files added to the judge package: manifest, verification, reproducibility report and a task walkthrough."""
from hashlib import sha256
from html import escape
import json

from .comparison import CONTROLLED_VARIANTS

VARIANT_NAMES = {"original": "Original", "rearranged": "Rearranged", "essential-failure": "Essential link failure",
                 "backup-failure": "Failed link with surviving backup"}
VARIANT_PURPOSE = {
    "original": "Can the model identify a working route in the starting diagram?",
    "rearranged": "Same links, new positions: does the model follow the links rather than the layout?",
    "essential-failure": "Does the model notice that this failed connection cuts the only route?",
    "backup-failure": "Another link visibly failed: can the model still find the surviving route?",
}
GRADES = {"correct": "Correct", "incorrect": "Incorrect", "unscorable": "Unscorable", "error": "Request failed"}


def _labels(task):
    return {node["id"]: node["label"] for node in task["diagram"].get("nodes", [])}


def _failed_link(task):
    names = _labels(task)
    link = next((e for e in task["diagram"].get("edges", []) if e["id"] == (task.get("comparison") or {}).get("changedLinkId")), None)
    return f"{names.get(link['from'], link['from'])} – {names.get(link['to'], link['to'])}" if link else None


def verification_records(tasks):
    """Both solvers' outputs in device names, as stored when each task was generated."""
    records = []
    for task in tasks:
        names, evidence = _labels(task), task.get("answerVerification") or {}
        records.append(dict(
            taskId=task["id"], setIndex=task["comparison"]["setIndex"], variant=task["comparison"]["variant"],
            referenceAnswer=task["referenceAnswer"], agreed=evidence.get("agreed"),
            primary=dict(method=evidence.get("primaryLabel"), reachable=(evidence.get("networkx") or {}).get("reachable"),
                         route=[names.get(n, n) for n in (evidence.get("networkx") or {}).get("path", [])]),
            independent=dict(method=evidence.get("independentLabel"), reachable=(evidence.get("bfs") or {}).get("reachable"),
                             visited=[names.get(n, n) for n in (evidence.get("bfs") or {}).get("visited", [])]),
            failedLink=_failed_link(task), graphSha256=evidence.get("graphSha256"), checkerVersion=evidence.get("checkerVersion"),
            explanation=task["explanation"]))
    return records


def manifest(experiment, tasks, proof_hashes, clean_path, proof_path, checked_in=None):
    return dict(
        experimentId=experiment["id"], name=experiment["name"], configuration=experiment["configuration"],
        generatorVersion=experiment.get("generatorVersion"), inputFingerprint=experiment.get("inputFingerprint"),
        checkedInManifest=checked_in,
        tasks=[dict(taskId=t["id"], setIndex=t["comparison"]["setIndex"], variant=t["comparison"]["variant"],
                    setSeed=t["comparison"].get("setSeed"), failureType=t["comparison"].get("failureType"),
                    changedLinkId=t["comparison"].get("changedLinkId"), question=t["question"],
                    referenceAnswer=t["referenceAnswer"], image=clean_path(t), imageSha256=t["imageSha256"],
                    proof=proof_path(t), proofSha256=proof_hashes[proof_path(t)],
                    graphSha256=(t.get("answerVerification") or {}).get("graphSha256")) for t in tasks])


def _real(run):
    return not (run["model"].startswith("mock/") or "mock" in (run.get("provider") or "").lower())


def featured_task(tasks, runs):
    """The first failed-link task on which saved real runs disagree; otherwise the first surviving-backup task."""
    order = {v: i for i, v in enumerate(CONTROLLED_VARIANTS)}
    ranked = sorted(tasks, key=lambda t: (t["comparison"]["setIndex"], -order.get(t["comparison"]["variant"], 0)))
    for task in ranked:
        grades = {r["status"] for run in runs if _real(run) for r in run["results"]
                  if r["taskId"] == task["id"] and r["status"] in ("correct", "incorrect")}
        if task["comparison"].get("failureType") and grades == {"correct", "incorrect"}:
            return task
    return next((t for t in ranked if t["comparison"]["variant"] == "backup-failure"), ranked[0])


def walkthrough_html(experiment, task, runs, record, reproducibility, clean, proof):
    variant = task["comparison"]["variant"]
    rows = []
    for run in runs:
        result = next((r for r in run["results"] if r["taskId"] == task["id"]), None)
        if result is None:
            continue
        same = result.get("imageSha256") == task["imageSha256"] if result.get("imageSha256") else None
        rows.append(f"<tr><td>{escape(run['model'])}<br><small>{escape(run.get('provider') or '')} · "
                    f"{'real saved run' if _real(run) else 'mock provider (test data)'} · {escape(run.get('createdAt', '')[:10])}</small></td>"
                    f"<td><code>{escape(str(result.get('rawResponse') or result.get('error') or ''))}</code></td>"
                    f"<td>{escape(GRADES.get(result['status'], result['status']))}</td>"
                    f"<td>{'same clean PNG' if same else 'hash not recorded' if same is None else 'different image'}</td></tr>")
    repro_row = next((r for r in (reproducibility or {}).get("tasks", []) if r.get("taskId") == task["id"]), None)
    route = " → ".join(record["primary"]["route"]) or "none"
    if variant == "backup-failure":
        summary = f"The marked link ({record['failedLink']}) is down. The devices are still connected through the highlighted backup route: {route}."
    elif variant == "essential-failure":
        summary = (f"The marked link ({record['failedLink']}) is down and no other active route remains. From Computer A the active links "
                   f"reach only: {', '.join(record['independent']['visited'])}. Server B is not among them.")
    else:
        summary = f"Every link is active. A working route is {route}."
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>One task, end to end</title><style>
body{{font:16px/1.55 system-ui,sans-serif;max-width:980px;margin:0 auto;padding:16px;color:#14212b;background:#f7f9fa}}
section{{background:#fff;border:1px solid #dce4e9;border-radius:10px;padding:16px;margin:14px 0}}img{{max-width:100%;border:1px solid #dce4e9;border-radius:6px}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #e6edf1;padding:6px;text-align:left;vertical-align:top}}
code{{word-break:break-all}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:14px}}summary{{cursor:pointer;font-weight:600}}
@media (prefers-color-scheme:dark){{body{{background:#0f171d;color:#e6edf1}}section{{background:#16222b;border-color:#2b3a45}}}}
</style></head><body>
<p><a href="review.html">← Back to the review</a></p>
<h1>One task, end to end</h1>
<p>{escape(experiment['name'])} · Set {task['comparison']['setIndex'] + 1} · {escape(VARIANT_NAMES.get(variant, variant))}. {escape(VARIANT_PURPOSE.get(variant, ''))}</p>
<section><h2>1. Clean input — exactly what the model received</h2><div class="grid"><img src="{clean}" alt="Clean input diagram">
<div><p><strong>{escape(task['question'])}</strong></p><p>{escape(task['assumptions'])}</p>
<p>Clean PNG SHA-256 <code>{task['imageSha256']}</code>. The proof, graph data and reference answer were not sent to any model.</p></div></div></section>
<section><h2>2. Verified reference</h2><details><summary>Try the question first, then reveal the answer and proof</summary>
<div class="grid"><img src="{proof}" alt="Proof image"><div><p style="font-size:1.4em"><strong>Verified answer — {escape(task['referenceAnswer'])}</strong></p>
<p>{escape(summary)}</p><p>{escape(task['explanation'])}</p></div></div></details></section>
<section><h2>3. How the answer was established and checked</h2>
<p><strong>Primary solver ({escape(str(record['primary']['method']))}):</strong> reachable {'Yes' if record['primary']['reachable'] else 'No'}; route {escape(route)}.</p>
<p><strong>Independent check ({escape(str(record['independent']['method']))}):</strong> reachable {'Yes' if record['independent']['reachable'] else 'No'}; visited {len(record['independent']['visited'])} devices: {escape(', '.join(record['independent']['visited']))}.</p>
<p>{'Both implementations agree. A disagreement would have stopped the task from being saved as verified.' if record['agreed'] else 'The implementations disagree; this task is not verified.'}</p>
<p>Graph SHA-256 <code>{record['graphSha256']}</code>. The offline verifier recomputes both solvers from the saved graph in results.json.</p></section>
<section><h2>4. Model replies on this exact image</h2><table><tr><th>Model</th><th>Raw reply</th><th>Grade</th><th>Image</th></tr>{''.join(rows) or '<tr><td colspan="4">No saved replies.</td></tr>'}</table></section>
<section><h2>5. Provenance</h2><p>Benchmark <code>{experiment['id']}</code> · seed <code>{escape(experiment['configuration']['seed'])}</code> ·
set seed <code>{escape(task['comparison'].get('setSeed', ''))}</code> · generator <code>{escape(str(experiment.get('generatorVersion')))}</code> · task <code>{task['id']}</code></p>
<p>Reproducibility: {escape(repro_row['result'] + ' in the check of ' + reproducibility['finishedAt'][:19] + ' UTC') if repro_row else 'no saved check'}. See reproducibility.json.</p></section>
</body></html>"""


def verify_extras(names, read, report, clean_path, proof_path):
    """Check the added evidence files agree with results.json and the packaged images."""
    tasks = {t["id"]: t for t in report["tasks"]}
    if "manifest.json" in names:
        data = json.loads(read("manifest.json"))
        if data["inputFingerprint"] != report["experiment"].get("inputFingerprint"):
            raise ValueError("manifest.json fingerprint differs from results.json.")
        if {e["taskId"] for e in data["tasks"]} != set(tasks):
            raise ValueError("manifest.json lists different tasks from results.json.")
        for entry in data["tasks"]:
            task = tasks[entry["taskId"]]
            if (entry["imageSha256"], entry["question"], entry["referenceAnswer"]) != (task["imageSha256"], task["question"], task["referenceAnswer"]):
                raise ValueError(f"manifest.json disagrees with results.json for task {entry['taskId']}.")
            if sha256(read(entry["image"])).hexdigest() != entry["imageSha256"] or sha256(read(entry["proof"])).hexdigest() != entry["proofSha256"]:
                raise ValueError(f"Image hash in manifest.json does not match the packaged file for task {entry['taskId']}.")
    if "verification.json" in names:
        for item in json.loads(read("verification.json")):
            task = tasks[item["taskId"]]
            expected = task["referenceAnswer"] == "Yes"
            if not item["agreed"] or item["primary"]["reachable"] != expected or item["independent"]["reachable"] != expected:
                raise ValueError(f"verification.json does not support the reference answer for task {item['taskId']}.")
    if "reproducibility.json" in names:
        repro = json.loads(read("reproducibility.json"))
        if repro.get("experimentId") != report["experiment"]["id"]:
            raise ValueError("reproducibility.json belongs to a different benchmark.")
        for row in repro.get("tasks", []):
            if row.get("taskId") in tasks and row.get("expectedImageSha256") not in (None, tasks[row["taskId"]]["imageSha256"]):
                raise ValueError("reproducibility.json refers to a different frozen image.")
        return repro.get("status")
    return None
