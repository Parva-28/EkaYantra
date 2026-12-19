"""Headline numbers: every figure worth quoting, computed from the saved results, never typed by hand.

    python -m backend.headline            # write submission/headline-numbers.json and HEADLINE-NUMBERS.md
    python -m backend.headline --check    # also fail if README.md quotes a headline differently

The video, the deck and the README should quote these figures and nothing else, so they cannot drift apart.
The fact sheet also answers the hard questions a reviewer is likely to ask, with the uncertainty in each number.
"""
import argparse
import json
from pathlib import Path
import sys

from .understanding import wilson

ROOT = Path(__file__).resolve().parents[1]
SUBMISSION = ROOT / "submission"
README = ROOT / "README.md"
REPORT = SUBMISSION / "headline-numbers.json"
SHEET = SUBMISSION / "HEADLINE-NUMBERS.md"
MINUS = "−"


def _load(name):
    return json.loads((SUBMISSION / name).read_text(encoding="utf-8"))


def _pct(low_high):
    return f"{round(low_high[0] * 100)}–{round(low_high[1] * 100)}%"


def _signed(points):
    return f"+{points:.1f}" if points >= 0 else f"{MINUS}{-points:.1f}"


def _network(audit):
    """Always-Yes, SmolVLM and Mistral on the frozen 16 diagrams and the unseen holdout."""
    sets = {}
    for block in audit["benchmarkRules"]:
        rows = sets.setdefault(block["set"], {})
        for row in block["rows"]:
            name = row["name"]
            key = ("always-yes" if name == "always Yes" else "smolvlm" if "SmolVLM" in name and row.get("sameAsAlwaysYes")
                   else "mistral" if "mistral-large" in name else None)
            if key:
                rows[key] = dict(correct=row["correct"], tasks=row["tasks"], outages=row["pairs"]["criticalFailure"],
                                 interval=wilson(row["correct"], row["tasks"]))
    return sets


def facts():
    """The headline figures, each with its source and, where it has one, the README wording that must match."""
    teach, audit, cross = _load("teach-results.json"), _load("trust-audit.json"), _load("cross-family-results.json")
    network = _network(audit)
    frozen, holdout = network["controlled-demo-v1"], network["controlled-holdout-v1"]
    tricky = sum(sum(counts.values()) for counts in audit["stress"]["outcome"]["tricky"].values())
    tricky_correct = sum(counts.get("correct", 0) for counts in audit["stress"]["outcome"]["tricky"].values())
    replay = audit["replay"]
    words = audit["textOnly"]
    out = []

    def add(key, label, value, source, readme=None, interval=None):
        out.append(dict(key=key, label=label, value=value, interval=interval, source=source, readme=readme))

    yes, smol, mistral = frozen["always-yes"], frozen["smolvlm"], frozen["mistral"]
    add("always-yes", "Answering Yes to every network diagram", f"{yes['correct']}/{yes['tasks']}, "
        f"{yes['outages'][0]} of {yes['outages'][1]} outages caught", "trust-audit.json", f"{yes['correct']}/{yes['tasks']}")
    add("smolvlm-network", "SmolVLM 0.5B on the network diagrams, graded exactly like always Yes",
        f"{smol['correct']}/{smol['tasks']}, {smol['outages'][0]} of {smol['outages'][1]} outages caught",
        "trust-audit.json", f"{smol['outages'][0]} of the {smol['outages'][1]} essential-link outages", _pct(smol["interval"]))
    add("mistral-network", "Mistral Large 4 on the frozen diagrams and the unseen holdout",
        f"{mistral['correct']}/{mistral['tasks']} and {holdout['mistral']['correct']}/{holdout['mistral']['tasks']}, "
        f"{mistral['outages'][0]} of {mistral['outages'][1]} outages caught", "trust-audit.json", None, _pct(mistral["interval"]))

    best = max(cross["totals"].items(), key=lambda item: item[1]["correct"])
    add("cross-family-best", "Best model in the cross-family study (144 tasks)",
        f"{best[1]['correct']}/{best[1]['graded']} graded", "cross-family-results.json",
        f"{best[1]['correct']}/{best[1]['graded']}", _pct(wilson(best[1]["correct"], best[1]["graded"])))
    add("cross-family-baseline", "Always giving the most common answer in the cross-family study",
        f"{cross['baseline']['correct']}/{cross['baseline']['tasks']}", "cross-family-results.json",
        f"{cross['baseline']['correct']}/{cross['baseline']['tasks']}")

    names = dict(seen="New pictures from the trained families", **{"held-out": "Families never trained on"})
    for split in ("seen", "held-out"):
        result = teach["results"][split]
        base, tuned = result["base"], result["tuned"]
        change = (tuned["accuracy"] - base["accuracy"]) * 100
        add(f"teach-{split}", f"Teach a Model: {names[split]}",
            f"{base['correct']}/{base['n']} → {tuned['correct']}/{tuned['n']} ({_signed(change)} pts, p = {result['test']['p']:.2g})",
            "teach-results.json", f"{_signed(change)} pts", f"base {_pct(base['interval'])}, trained {_pct(tuned['interval'])}")
    chart = teach["results"]["real-charts"]
    change = (chart["tuned"]["accuracy"] - chart["base"]["accuracy"]) * 100
    add("teach-chartqa", "Teach a Model: ChartQA real charts (harm if it drops more than 2 points)",
        f"{chart['base']['correct']}/{chart['base']['n']} → {chart['tuned']['correct']}/{chart['tuned']['n']} ({_signed(change)} pts)",
        "teach-results.json", f"{_signed(change)} pts")
    add("teach-verdict", "Teach a Model verdict, by the rule fixed before training", teach["verdict"]["summary"], "teach-results.json")

    add("tricky", "Tricky replies (hedges, two answers, self-corrections) graded correct",
        f"{tricky_correct} of {tricky}", "trust-audit.json", f"None of {tricky} tricky replies" if not tricky_correct else None)
    add("replay", "Saved grades that reproduce when every reply is graded again",
        f"{replay['reproduced']:,} of {replay['replies']:,}", "trust-audit.json", f"{replay['reproduced']:,} of {replay['replies']:,}")
    add("words-only", "Question words alone, no image, against always giving the most common answer",
        f"{words['textOnly']}/{words['tasks']} vs {words['majority']}/{words['tasks']}", "trust-audit.json",
        f"{words['textOnly']}/{words['tasks']}")
    human = audit.get("humanCheck")
    if human:
        agreed = f"{human['agreed']} of {human['items']}"
        add("human-check", "A person's blind labels against the grader on saved replies (one rater)",
            f"{agreed} agree, kappa {human['kappa']:.2f}; grader credit the person withheld: {human['graderOnlyCredit']}",
            "trust-audit.json", agreed)
    return out, dict(frozen=frozen, holdout=holdout, teach=teach, human=human)


def check(text, items):
    """README wordings that do not appear in the text, so a stale or retyped figure fails loudly."""
    return [f"{item['key']}: README should say \"{item['readme']}\"" for item in items
            if item["readme"] and item["readme"] not in text]


QUESTIONS = """## Hard questions, answered with the numbers above

**Sixteen diagrams is a small set. What does 16/16 prove?** On its own, a 95% interval of {mistral_ci}. The finding does
not rest on accuracy. It rests on the four outage diagrams: Mistral caught {mistral_out}, while SmolVLM and the
always-Yes rule caught {smol_out}. The unseen holdout, with different topologies, repeated it ({holdout_mistral} and
{holdout_smol}). These are screening results, not a ranking.

**Three of four diagrams answer Yes. Is the set biased?** On purpose, and in the open. Most failed links in a real network
have a backup, so Yes is usually right. That is exactly why always-Yes is printed beside every run and the outage diagrams
are scored on their own: a model that scores 75% by saying Yes catches no outage.

**Did training hurt the model?** Not measurably on unseen families: the drop has p = {held_p}, so it is not significant.
The claim is "no measured transfer", not "training hurts". ChartQA dropped {chart_drop} points, which the rule fixed
before training counts as harm. It is one model and one training run.

**Are the two answer solvers really independent?** They share the generated data, not the code. For network diagrams,
NetworkX and a separate breadth-first search must agree, or the batch is rejected. A third check reads network answers from the rendered PNG
alone (`backend/families/network_pixels.py`), so a drawing that does not show its answer is caught.

**Who checks the grader?** The Trust Audit attacks it with tricky replies, replays every saved grade and compares every
run with rules that never look at the image. {human_line}

**What did it cost?** Nothing. Free tiers for every hosted model, local models on a laptop and a free Kaggle T4 for
training.
"""


def _human_line(human):
    if not human:
        return ("Human agreement comes from a blind sheet of 100 saved replies with the grader's verdicts hidden; "
                "it has not been labelled yet.")
    return (f"A person labelled {human['items']} saved replies blind and agreed with the grader on {human['agreed']} "
            f"(Cohen's kappa {human['kappa']:.2f}). Times the grader gave credit the person withheld: "
            f"{human['graderOnlyCredit']}. {human['formatRule']} of the disagreements are replies the grader "
            "refused because they were not a bare answer. It is one rater, so say so when quoting the agreement.")


def write(items, context):
    frozen, holdout, teach = context["frozen"], context["holdout"], context["teach"]
    REPORT.write_text(json.dumps(dict(facts=items), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["# Headline numbers", "",
             "Generated by `python -m backend.headline` from the saved results. Quote these in the video, the deck and the "
             "README, and nothing else. Intervals are 95% Wilson intervals.", "",
             "| What | Number | 95% interval | Source |", "|---|---|---|---|"]
    lines += [f"| {item['label']} | {item['value']} | {item['interval'] or ''} | `{item['source']}` |" for item in items]
    chart = teach["results"]["real-charts"]
    lines += ["", QUESTIONS.format(
        mistral_ci=_pct(frozen["mistral"]["interval"]),
        mistral_out=f"{frozen['mistral']['outages'][0]} of {frozen['mistral']['outages'][1]}",
        smol_out=f"{frozen['smolvlm']['outages'][0]} of {frozen['smolvlm']['outages'][1]}",
        holdout_mistral=f"Mistral {holdout['mistral']['correct']}/{holdout['mistral']['tasks']}",
        holdout_smol=f"SmolVLM {holdout['smolvlm']['correct']}/{holdout['smolvlm']['tasks']} with "
                     f"{holdout['smolvlm']['outages'][0]} outages caught",
        held_p=f"{teach['results']['held-out']['test']['p']:.2g}",
        chart_drop=f"{(chart['base']['accuracy'] - chart['tuned']['accuracy']) * 100:.1f}",
        human_line=_human_line(context["human"]))]
    SHEET.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail if README.md quotes a headline differently")
    args = parser.parse_args()
    items, context = facts()
    write(items, context)
    print(f"Wrote {REPORT} and {SHEET}.")
    problems = check(README.read_text(encoding="utf-8"), items) if args.check else []
    for problem in problems:
        print(problem)
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    main()
