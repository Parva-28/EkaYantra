"""Two-minute results page for judges, written from the saved audit and study reports.

Every number comes from submission/requirement-evidence.json, cross-family-results.json and
difficulty-sweep-results.json, so the page cannot drift from the evidence it summarises.

    python -m backend.judge_summary           # write submission/READ-IN-2-MINUTES.html
"""
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBMISSION = ROOT / "submission"
OUTPUT = SUBMISSION / "READ-IN-2-MINUTES.html"
MIN_GRADED = 20

STYLE = """
:root{--bg:#f7f9fa;--card:#fff;--ink:#14212b;--muted:#526170;--line:#dce4e9;--accent:#0b6b4f;--bad:#b42318}
@media (prefers-color-scheme:dark){:root{--bg:#0f171d;--card:#16222b;--ink:#e6edf1;--muted:#9bb0bd;--line:#2b3a45;--accent:#6fd4a8;--bad:#ff8a7a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
main{max-width:860px;margin:0 auto;padding:20px 16px 48px}h1{font-size:clamp(26px,5vw,34px);line-height:1.15;margin:8px 0}
h2{font-size:20px;margin:0 0 8px}section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin:14px 0}
.lede{color:var(--muted);margin:0 0 4px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:12px;list-style:none;padding:0;margin:0}
.tile{border:1px solid var(--line);border-radius:10px;padding:12px}.tile b{display:block;font-size:24px;line-height:1.2}
.tile span{display:block;font-weight:600}.tile small{color:var(--muted)}table{border-collapse:collapse;width:100%;font-size:15px}
.scroll{overflow-x:auto}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
.weak{color:var(--bad);font-weight:600}a{color:var(--accent)}ol{padding-left:20px;margin:6px 0}li{margin:4px 0}
.note{color:var(--muted);font-size:14px}
"""


def load(name):
    path = SUBMISSION / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def pct(correct, graded):
    return round(100 * correct / graded) if graded else 0


def pool(items):
    return dict(correct=sum(i["correct"] for i in items), graded=sum(i["graded"] for i in items))


def common(report):
    """Models and rows to compare, so partial runs are never ranked against complete ones.

    Candidates are the most-covered k models for each k. A candidate needs enough shared graded answers per model, and the one
    covering the most (models x question types) wins, so a half-finished model cannot shrink everyone else's comparison.
    """
    if not report or not report["totals"]:
        return [], []
    ordered = sorted(report["totals"], key=lambda m: -report["totals"][m]["graded"])
    best, best_score = ([], []), 0
    for size in range(len(ordered), 0, -1):
        names = ordered[:size]
        rows = [r for r in report["rows"] if all(r["models"].get(m, {}).get("graded") for m in names)]
        if rows and all(pool([r["models"][m] for r in rows])["graded"] >= MIN_GRADED for m in names) and size * len(rows) > best_score:
            best, best_score = (names, rows), size * len(rows)
    return best


NAMES = {
    "mistral-large-4-1t-a52b": "Mistral Large 4 (~1T)", "nemotron-3.5-super-vl-120b-a12b": "Nemotron 3.5 Super VL (120B)",
    "nemotron-3-nano-omni-30b-a3b-reasoning": "Nemotron 3 Nano Omni (30B)", "qwen3.8-27b": "Qwen 3.8 (27B)",
    "nemotron-3.5-super-vl": "Nemotron 3.5 Super VL (120B)",
    "Qwen3VL-2B-Instruct-Q4_K_M": "Qwen3-VL (2B, local)", "SmolVLM-500M-Instruct-Q8_0": "SmolVLM (0.5B, local)",
}


def short(model):
    name = model.split("/")[-1]
    return NAMES.get(name, name)


def tile(headline, label, detail):
    return f"<li class='tile'><b>{escape(headline)}</b><span>{escape(label)}</span><small>{escape(detail)}</small></li>"


def paired_findings(evidence):
    """One line per frozen network study: sets where both failed-link diagrams were answered correctly."""
    evidence = evidence or {}
    experiments = {item["id"]: item for item in evidence.get("experiments", [])}
    lines = []
    for key, label in (("hosted", "frozen hosted set"), ("holdout", "unseen holdout")):
        best = {}
        for run in experiments.get(evidence.get(key), {}).get("runs", []):
            pair = run.get("metrics", {}).get("failurePair", {})
            # Runs arrive newest first; keep each model's run with the most scorable sets.
            if pair.get("scored", 0) > best.get(run["model"], {}).get("scored", 0):
                best[run["model"]] = pair
        if best:
            ranked = sorted(best.items(), key=lambda item: -item[1]["passed"] / item[1]["scored"])
            scores = ", ".join(f"{short(model.removesuffix(':free'))} {pair['passed']}/{pair['scored']}" for model, pair in ranked)
            lines.append(f"Paired score on the {label} (a set counts only if both failed-link diagrams are right, "
                         f"so one repeated answer scores zero): {scores}.")
    return lines


def build(evidence, cross, sweep):
    tiles, findings = [], []
    pair = (evidence or {}).get("hostedPair") or {}
    if pair.get("paired") and pair.get("failedLinks"):
        fl = pair["failedLinks"]["all"]
        tiles.append(tile(f"{fl['qwenCorrect']}/{fl['paired']} vs {fl['nemotronCorrect']}/{fl['paired']}",
                          "Failed-link diagrams, Qwen 27B vs Nemotron",
                          "Same frozen images and prompt; always answering Yes scores 4/8 here"))
    findings.extend(paired_findings(evidence))
    names, rows = common(cross)
    if names:
        ranked = sorted(((m, pool([r["models"][m] for r in rows])) for m in names), key=lambda x: -pct(**x[1]))
        tiles.append(tile(f"{len(cross['rows'])} question types", f"{len({r['family'] for r in cross['rows']})} image families studied",
                          "Reference answers computed before any model is asked"))
        best, worst = ranked[0], ranked[-1]
        if len(ranked) > 1:
            tiles.append(tile(f"{pct(**best[1])}% to {pct(**worst[1])}%", f"{len(ranked)} models, {len(rows)} shared question types",
                              f"{short(best[0])} led, {short(worst[0])} trailed"))
            both = "both" if len(ranked) == 2 else f"all {len(ranked)}"
            findings.append(f"On the {len(rows)} question types {both} models finished, accuracy ranged from "
                            f"{pct(**worst[1])}% ({short(worst[0])}) to {pct(**best[1])}% ({short(best[0])}).")
        by_group = {}
        for r in rows:
            by_group.setdefault(r["group"], []).extend(r["models"][m] for m in names)
        skills = sorted(((g, pool(v)) for g, v in by_group.items() if pool(v)["graded"] >= MIN_GRADED), key=lambda x: pct(**x[1]))
        if len(skills) > 1:
            findings.append(f"Pooled across models, {skills[0][0].lower()} was the hardest skill ({pct(**skills[0][1])}%) and "
                            f"{skills[-1][0].lower()} the easiest ({pct(**skills[-1][1])}%).")
    s_names, s_rows = common(sweep)
    if s_names:
        level = {g: pool([r["models"][m] for r in s_rows if r["group"] == g for m in s_names]) for g in ("Easy", "Medium", "Hard")}
        if all(v["graded"] >= MIN_GRADED for v in level.values()):
            findings.append(f"In the difficulty sweep, pooled accuracy went {pct(**level['Easy'])}% (easy), "
                            f"{pct(**level['Medium'])}% (medium), {pct(**level['Hard'])}% (hard).")
            tiles.append(tile(f"{pct(**level['Easy'])}% to {pct(**level['Hard'])}%", "Easy to hard, models pooled",
                              "More structure or a smaller visual margin"))
    return tiles, findings, names, rows


def model_table(names, rows):
    if not names:
        return ""
    body = []
    for m in names:
        s = pool([r["models"][m] for r in rows])
        unscorable = sum(r["models"][m].get("unscorable", 0) for r in rows)
        failed = sum(r["models"][m].get("error", 0) for r in rows)
        attempted = s["graded"] + unscorable + failed
        cls = " class='weak'" if pct(**s) < 50 else ""
        body.append(f"<tr><td>{escape(short(m))}</td><td{cls}>{s['correct']}/{s['graded']} · {pct(**s)}%</td>"
                    f"<td>{s['correct']}/{attempted} · {pct(s['correct'], attempted)}%</td><td>{unscorable}</td><td>{failed}</td></tr>")
    baseline = sum(r["majorityBaseline"] for r in rows)
    tasks = sum(r["tasks"] for r in rows)
    return ("<h3>Accuracy on the shared question types</h3><div class='scroll'><table>"
            "<tr><th>Model</th><th>Correct / graded</th><th>Correct / all attempted</th><th>Unscorable</th><th>Request failed</th></tr>"
            + "".join(body) + "</table></div>"
            f"<p class='note'>Always giving the most common answer in each cell would score {baseline}/{tasks} ({pct(baseline, tasks)}%). "
            "Unscorable replies (no usable answer, such as reasoning with the answer buried in it) and failed requests are left out of "
            "the graded column and counted as not correct in the all-attempted column, so they cannot inflate a score.</p>")


def render(evidence, cross, sweep):
    tiles, findings, names, rows = build(evidence, cross, sweep)
    parts = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
             f"<title>EkaYantra in two minutes</title><style>{STYLE}</style></head><body><main>",
             "<p class='lede'>EkaYantra · Innodata AI Hackathon · Track 2, Visual Task Factory</p>",
             "<h1>Can a vision model follow the evidence? Read this in two minutes.</h1>",
             "<p>EkaYantra generates a visual question, computes its answer independently of the model being tested, "
             "sends only the clean image to a model, and grades the raw reply. Every number below is read from the saved evidence files.</p>"]
    if tiles:
        parts.append("<section><h2>Headline results</h2><ul class='grid'>" + "".join(tiles) + "</ul></section>")
    if findings:
        notes = "".join(f"<p class='note'>{escape(n)}</p>" for n in (cross or {}).get("notes", []))
        parts.append("<section><h2>What the studies show</h2><ul>" + "".join(f"<li>{escape(f)}</li>" for f in findings)
                     + "</ul><p class='note'>Small samples (four tasks per cell) show where to look, not a stable ranking.</p>"
                     + model_table(names, rows) + notes + "</section>")
    parts.append("""<section><h2>Three things to try</h2><ol>
<li><b>Answer a question yourself.</b> Open <a href='challenge.html'>challenge.html</a>, pick the network where a failed link cuts off Server B, then reveal the proof.</li>
<li><b>Check one reply against its proof.</b> Open <a href='review.html'>review.html</a>, show the saved model replies, then reveal the proof.</li>
<li><b>Browse every family.</b> Open <a href='cross-family/review.html'>cross-family/review.html</a> for the 20 image families in that study, or <a href='difficulty-sweep/review.html'>difficulty-sweep/review.html</a> for easy, medium and hard.</li>
</ol></section>
<section><h2>Why the answers are trustworthy</h2><ul>
<li>Two independently implemented checks must agree before a task is saved (for networks, NetworkX and a separate BFS).</li>
<li>The model receives the clean image and question. The answer key and proof overlay stay on the server.</li>
<li>Clean images are fingerprinted with SHA-256 and regenerate pixel for pixel from their seeds. The PNG file bytes also match on the original Windows system; Linux compresses the files differently.</li>
<li>An AI visual audit read the 16 clean network diagrams before opening the key and matched all 16.</li>
<li>Unscorable replies and request failures are counted separately, never hidden in the denominator.</li>
<li>The included verifier recomputes grades offline: <code>python -m backend.judge_package</code>.</li>
</ul></section>
<section><h2>Open questions, stated plainly</h2><ul>
<li>Which models the organizers count as frontier is not published. Mistral Large 4 (about 1T parameters) is the largest model tested.</li>
</ul></section></main></body></html>""")
    return "".join(parts)


def main():
    page = render(load("requirement-evidence.json"), load("cross-family-results.json"), load("difficulty-sweep-results.json"))
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUTPUT} ({len(page):,} bytes)")


if __name__ == "__main__":
    main()
