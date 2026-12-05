"""Offline visual readback of the frozen hosted benchmark, joined by clean PNG hash."""
import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from .comparison import hosted_pair_metrics
from .evaluation import read_question_png
from .judge_package import clean_path, proof_path, verify_package


def compare_readback(tasks, responses):
    by_hash = {task["imageSha256"]: task for task in tasks}
    reads = responses["reads"]
    if (len(by_hash) != len(tasks) or len(reads) != len(tasks)
            or {row["imageSha256"] for row in reads} != set(by_hash)):
        raise ValueError("The review must cover every frozen image exactly once.")
    rows = []
    for row in reads:
        task = by_hash[row["imageSha256"]]
        if row["answer"] not in ("Yes", "No", "Unsure"):
            raise ValueError("A card contains an invalid answer.")
        rows.append((row, task, row["answer"] == task["referenceAnswer"]))
    return rows


def check_observed_routes(rows):
    """Verify each hop recorded during the AI visual audit against saved active links."""
    routes = 0
    for row, task, _ in rows:
        if row["answer"] != "Yes":
            continue
        graph = task["diagram"]
        ids = {node["label"]: node["id"] for node in graph["nodes"]}
        names = {"A": "Computer A", "B": "Server B"}
        route = [ids[names.get(token, "Router " + token)] for token in row["observation"].split(" > ")]
        active = {frozenset((edge["from"], edge["to"])) for edge in graph["edges"] if edge["status"] == "active"}
        if route[0] != graph["source"] or route[-1] != graph["target"] or any(
                frozenset(hop) not in active for hop in zip(route, route[1:])):
            raise ValueError(f"Invalid observed route on card {row['card']}.")
        routes += 1
    return routes


STYLE = """
*{box-sizing:border-box}html{background:#f4f7f5;color:#172d28;font:16px/1.55 system-ui,sans-serif}
body{max-width:1080px;margin:0 auto;padding:clamp(18px,4vw,46px)}h1,h2,h3,p{margin:0 0 .65em}
h1{font-size:clamp(1.8rem,4vw,2.6rem);line-height:1.12;letter-spacing:-.035em}h2{font-size:1.3rem}
section,article{margin:18px 0;padding:clamp(16px,2.4vw,28px);background:white;border:1px solid #c8d8ce;border-radius:14px}
.split{display:grid;grid-template-columns:minmax(0,1.16fr) minmax(0,1fr);gap:22px;align-items:start}
img{display:block;max-width:100%;height:auto}button,summary{cursor:pointer;font:inherit;font-weight:650}
button{border:0;border-radius:8px;background:#075642;color:white;padding:10px 18px}
summary,a{color:#065b47}summary{padding:8px 0}a:focus-visible,button:focus-visible,summary:focus-visible,input:focus-visible{outline:3px solid #1678ac;outline-offset:2px}
fieldset{border:0;margin:0;padding:0}label{display:inline-flex;align-items:center;gap:5px;margin:6px 14px 6px 0}
.note{display:grid;gap:4px}input[type=text]{width:100%;padding:8px;font:inherit}code,pre{overflow-wrap:anywhere;white-space:pre-wrap}
pre{font:600 1.18rem/1.5 system-ui;margin:2px 0 10px}.table{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left}
td,th{padding:8px;border-bottom:1px solid #cedbd4}small{color:#455d54}@media(max-width:680px){.split{grid-template-columns:1fr}}
"""


def page(title, body):
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{escape(title)} · EkaYantra</title>'
            f'<style>{STYLE}</style><main><h1>{escape(title)}</h1>{body}</main></html>')


def blind_form(store, tasks):
    cards = []
    for index, task in enumerate(sorted(tasks, key=lambda t: sha256(
            ("human-review/" + t["imageSha256"]).encode()).digest()), 1):
        digest = task["imageSha256"]
        png = read_question_png(store, task)
        if sha256(png).hexdigest() != digest:
            raise ValueError(f"Image mismatch on card {index}.")
        options = "".join(f'<label><input type="radio" name="a{index}" value="{answer}" required>{answer}</label>'
                          for answer in ("Yes", "No", "Unsure"))
        cards.append(f'<article data-hash="{digest}"><h2>Card {index:02}</h2><div class="split">'
                     f'<img alt="Network diagram for card {index}" src="data:image/png;base64,{b64encode(png).decode()}">'
                     f'<div><fieldset><legend>{escape(task["question"])}</legend>{options}</fieldset>'
                     '<label class="note">Route, or anything hard to read (optional)<input type="text"></label>'
                     '</div></div></article>')
    script = """
<script>
const form=document.querySelector('form');
form.addEventListener('submit',event=>{
  event.preventDefault();
  const reads=Array.from(form.querySelectorAll('article'),(card,index)=>({
    card:index+1,imageSha256:card.dataset.hash,answer:card.querySelector(':checked').value,
    observation:card.querySelector('input[type=text]').value.trim()
  }));
  const url=URL.createObjectURL(new Blob([JSON.stringify({reads},null,2)],{type:'application/json'}));
  const link=document.createElement('a');link.href=url;link.download='diagram-review.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
  document.querySelector('[role=status]').textContent='Responses ready to return in diagram-review.json.';
});
</script>"""
    return page("Independent diagram review",
                "<p>Trace active connections from Computer A to Server B. Choose Unsure if the image is ambiguous. "
                "Complete all cards, download your responses, and return the JSON file to the person running the study.</p>"
                "<form>" + "".join(cards) + '<button>Download my responses</button><p role="status"></p></form>' + script)


def audit_html(tasks, record):
    rows = compare_readback(tasks, record)
    route_count = check_observed_routes(rows)
    body = (f'<p>{escape(record["scope"])}</p><p><strong>{sum(match for _, _, match in rows)}/{len(rows)}'
            f' answers matched the verified key.</strong> The {route_count} recorded Yes routes each follow active links.</p>'
            f'<p>{escape(record["notation"])}</p><div class="table"><table><thead><tr><th>Clean card</th><th>Read</th>'
            '<th>Key</th><th>Recorded visual evidence</th></tr></thead><tbody>')
    for row, task, _ in rows:
        body += (f'<tr><td><a href="{clean_path(task)}">{row["card"]:02}</a></td><td>{escape(row["answer"])}</td>'
                 f'<td>{escape(task["referenceAnswer"])}</td><td>{escape(row["observation"])}</td></tr>')
    return page("AI visual audit", body + '</tbody></table></div><p><a href="visual-readback.json">Original recorded answers</a></p>')


def hosted_case(report):
    tasks = report["tasks"]
    match = hosted_pair_metrics(tasks, report["evaluations"])
    runs = {run["id"]: run for run in report["evaluations"]}
    pair = [runs[match[key]] for key in ("qwenRunId", "nemotronRunId")]
    by_task = [{row["taskId"]: row for row in run["results"]} for run in pair]
    task = next(t for t in tasks if t["comparison"]["variant"] == "backup-failure"
                and [result.get(t["id"], {}).get("status") for result in by_task] == ["correct", "incorrect"])
    saved = ""
    for run, records in zip(pair, by_task, strict=True):
        row = records[task["id"]]
        saved += (f'<p><small>{escape(run["model"])} · {escape(run["provider"])}</small></p>'
                  f'<pre>{escape(row["rawResponse"])}</pre>')
    body = (f'<p>Set {task["comparison"]["setIndex"] + 1} · Frozen Controlled Network Benchmark</p>'
            f'<section class="split"><div><h2>Clean model input</h2><img src="{clean_path(task)}" '
            f'alt="Original image sent to both models"></div><div><h2>{escape(task["question"])}</h2>'
            '<p>Trace the solid links. A dashed link with a cross cannot carry traffic.</p>'
            f'<details id="answers"><summary>Show saved model replies</summary>{saved}</details>'
            f'<details id="proof"><summary>Reveal proof</summary><p><b>Verified answer · {escape(task["referenceAnswer"])}</b></p>'
            f'<p>{escape(task["explanation"])}</p><img src="{proof_path(task)}" alt="Verified active route"></details>'
            '</div></section><section id="scores"><h2>How did the models perform across the benchmark?</h2>'
            '<div class="table"><table><thead><tr><th>Frozen subset</th><th>Both graded / eligible</th>'
            '<th>Qwen correct</th><th>Nemotron correct</th></tr></thead><tbody>')
    for label, row in (("All diagrams", match), ("Failed links", match["failedLinks"]["all"]),
                       ("Essential link failed", match["failedLinks"]["essential"]),
                       ("Backup route survived", match["failedLinks"]["backup"])):
        body += (f'<tr><th>{label}</th><td>{row["paired"]}/{row["eligible"]}</td>'
                 f'<td>{row["qwenCorrect"]}/{row["paired"]}</td><td>{row["nemotronCorrect"]}/{row["paired"]}</td></tr>')
    body += ('</tbody></table></div><p>Each model attempted all 16. A score here uses replies that could be graded '
             'for both models on the same image and prompt.</p><a href="review.html#hosted-match">Inspect runs and exclusions</a>'
             ' · <a href="visual-readback.html">Read the AI visual audit</a></section>')
    return page("Does a failed link always disconnect the network?", body)


def main():
    parser = argparse.ArgumentParser(description="Score a returned diagram review against verified offline evidence.")
    parser.add_argument("evidence", type=Path, help="Extracted hosted-controlled evidence folder")
    parser.add_argument("responses", type=Path)
    args = parser.parse_args()
    try:
        verify_package(args.evidence)
        tasks = json.loads((args.evidence / "results.json").read_bytes())["tasks"]
        responses = json.loads(args.responses.read_bytes())
        rows = compare_readback(tasks, responses)
        print(f"{sum(match for _, _, match in rows)}/{len(rows)} answers agreed with the key.")
        print(f"{sum(row['answer'] == 'Unsure' for row, _, _ in rows)} unsure.")
        for row, task, match in rows:
            if not match or row.get("observation"):
                print(f"Card {row['card']}: {row['answer']} | key {task['referenceAnswer']} | {row.get('observation', '')}")
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.exit(1, f"Readback verification failed: {exc}\n")


if __name__ == "__main__":
    main()
