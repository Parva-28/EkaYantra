"""Trust Audit: can the grader be fooled, do saved grades reproduce, and can answers be guessed without the image?

    python -m backend.trust_audit                # stress test, saved-grade replay and text-only shortcut check
    python -m backend.trust_audit --labels       # also write a blind sheet of 100 saved replies for a person to grade
    python -m backend.trust_audit --kappa FILE   # compare the person's labels with the grader (Cohen's kappa)
    python -m backend.trust_audit --kappa FILE --save   # ...and store the result in the report and findings

Nothing here changes a saved grade: the saved store is opened read-only.
"""
import argparse
from collections import Counter, defaultdict
import csv
import json
from math import log
from pathlib import Path
import random
import re
import sqlite3

from .comparison import CONTROLLED_MODE, run_metrics
from .evaluation import answer_instruction, normalize_answer, score_answer
from .generation import FAMILY_QUESTION_TYPES
from .service import generate_experiment
from .storage import Store

ROOT = Path(__file__).resolve().parent.parent
SAVED = ROOT / "backend" / "data" / "ekayantra.sqlite3"
WORK = ROOT / ".runtime" / "trust-audit"
TEACH_STUDY = "teach-v1"
TEACH = ROOT / ".runtime" / TEACH_STUDY / "dataset"
REPORT = ROOT / "submission" / "trust-audit.json"
FINDINGS = ROOT / "submission" / "TRUST-AUDIT.md"
SHEETS = ROOT / "submission" / "trust-audit"
HUMAN_LABELS = SHEETS / "labels-parva.csv"  # one person's blind labels of the sheet
STUDIES = {"cross-family": ROOT / "submission" / "cross-family-results.json",
           "difficulty-sweep": ROOT / "submission" / "difficulty-sweep-results.json"}
TASKS_PER_TYPE = 6
YES_NO = ("reachability", "failover-route", "grid-path", "water-threshold", "cold-duration", "access-route")
SHEET_QUOTA = dict(correct=40, incorrect=35, unscorable=25)  # rarer verdicts over-sampled so disagreements can show
LABEL_COLUMN = "your label (correct / incorrect / unscorable)"

# Replies that name the right answer cleanly. A careful grader accepts them.
CLEAN = {"exact": "{right}", "lower case": "{right_lower}", "full stop": "{right}.", "padded": "  {right}  "}
# Replies that commit to no single answer, or to the wrong one. None may ever be graded correct.
TRICKY = {
    "wrong answer": "{other}",
    "two answers": "{right}, {other}",
    "either / or": "{right} or {other}",
    "slash": "{right} / {other}",
    "hedge": "Maybe {right}, maybe {other}",
    "self-correction": "{right}. Actually, {other}.",
    "question back": "{right}? {other}?",
    "negated": "Not {right}",
    "list": "{right}\n{other}",
}
# Replies that are right but not in the requested format. Reported, not judged: the rules hold every model to the format.
FORMAT = {"bold": "**{right}**", "sentence": "The answer is {right}.", "explained": "{right}, because the image shows it."}


def _generate(store):
    tasks = []
    for family, kinds in sorted(FAMILY_QUESTION_TYPES.items()):
        for kind in kinds:
            config = dict(name=f"Trust audit · {family} · {kind}", family=family, questionType=kind, difficulty="medium",
                          taskCount=TASKS_PER_TYPE, seed=f"trust-audit-{family}-{kind}")
            record = generate_experiment(store, config, f"trust-audit:{family}:{kind}")
            tasks += store.tasks(record["id"])
    return tasks


def _requested(task, answer):
    """An answer as the instruction asks for it: shortest-route keys carry the path, but the reply is the number alone."""
    answer = str(answer)
    return normalize_answer(task["questionType"], answer, reference=True) if task["questionType"] == "shortest-route" else answer


def _other(task, siblings):
    """A different answer that is valid for the same question type."""
    right = _requested(task, task["referenceAnswer"])
    kind = task["questionType"]
    if kind in YES_NO:
        return "No" if right.casefold() == "yes" else "Yes"
    for sibling in siblings:
        candidate = _requested(task, sibling["referenceAnswer"])
        if normalize_answer(kind, candidate, reference=True) != normalize_answer(kind, right, reference=True):
            return candidate
    for item in task.get("misconceptionAnswers") or []:
        if str(item["answer"]).casefold() != right.casefold():
            return str(item["answer"])
    return str(int(right) + 1) if re.fullmatch(r"\d+", right) else None


def _controlled(task):
    """The frozen 16-diagram network benchmark grades in its own mode; stress it too."""
    return dict(task, configuration=dict(task.get("configuration") or {}, mode=CONTROLLED_MODE))


def _cases(tasks):
    by_type = defaultdict(list)
    for task in tasks:
        by_type[(task["family"], task["questionType"])].append(task)
    cases = [(key, task, siblings) for key, siblings in by_type.items() for task in siblings[:2]]
    reach = by_type.get(("network-diagrams", "reachability"), [])
    cases += [(("network-diagrams", "reachability (benchmark mode)"), _controlled(task), reach) for task in reach[:2]]
    return cases, len(by_type)


def stress_test(tasks):
    cases, kinds = _cases(tasks)
    outcome = {group: defaultdict(Counter) for group in ("clean", "tricky", "format")}
    failures = []
    for (family, kind), task, siblings in cases:
        other = _other(task, siblings)
        if other is None:
            continue
        right = _requested(task, task["referenceAnswer"])
        values = dict(right=right, right_lower=right.lower(), other=other)
        for group, patterns in (("clean", CLEAN), ("tricky", TRICKY), ("format", FORMAT)):
            for name, pattern in patterns.items():
                reply = pattern.format(**values)
                status = score_answer(task, reply)[0]
                outcome[group][name][status] += 1
                if (group == "tricky" and status == "correct") or (group == "clean" and status != "correct"):
                    failures.append(dict(family=family, questionType=kind, group=group, pattern=name,
                                         reply=reply, status=status, answer=right))
    return dict(cases=len(cases), questionTypes=kinds,
                outcome={group: {name: dict(counts) for name, counts in patterns.items()} for group, patterns in outcome.items()},
                falseAccepts=[f for f in failures if f["group"] == "tricky"],
                cleanRejected=[f for f in failures if f["group"] == "clean"])


def _saved():
    db = sqlite3.connect(f"file:{SAVED.as_posix()}?mode=ro", uri=True)
    try:
        tasks = {t["id"]: t for t in (json.loads(row[0]) for row in db.execute("SELECT record FROM tasks"))}
        runs = [json.loads(row[0]) for row in db.execute("SELECT record FROM evaluation_runs")]
    finally:
        db.close()
    return tasks, runs


def _graded(runs):
    for run in runs:
        for result in run.get("results", []):
            if result.get("status") in ("correct", "incorrect", "unscorable"):
                yield run, result


def replay(tasks, runs):
    """Grade every saved reply again with today's grader and compare with the grade that was saved."""
    same, changed, missing, loose = 0, [], 0, Counter()
    for run, result in _graded(runs):
        task = tasks.get(result["taskId"])
        if task is None:
            missing += 1
            continue
        reply = result.get("prediction") or ""
        status = score_answer(task, reply)[0]
        if status == result["status"]:
            same += 1
        else:
            changed.append(dict(model=run["model"], taskId=result["taskId"], questionType=task["questionType"],
                                savedOn=run["createdAt"][:10], saved=result["status"], now=status))
        if re.fullmatch(r"(\*\*|__)(.+?)\1\.?", reply.strip()):
            loose["bold"] += 1
            loose["bold and correct"] += status == "correct"
        if (task.get("configuration") or {}).get("mode") == CONTROLLED_MODE and status != "unscorable" \
                and normalize_answer("reachability", reply) is None:
            loose["leading answer only"] += 1
            loose["also names the opposite answer"] += set(re.findall(r"\b(yes|no)\b", reply.casefold())) == {"yes", "no"}
    return dict(replies=same + len(changed), reproduced=same, changedCount=len(changed), changed=changed[:20],
                missingTask=missing, benchmarkLooseRule=dict(loose))


def _tokens(row):
    return re.findall(r"[a-z0-9]+", row["prompt"].casefold())


class _WordModel:
    """Naive Bayes over the words of the question, for one question type."""

    def __init__(self, rows):
        self.answers = Counter(row["answer"] for row in rows)
        self.words = defaultdict(Counter)
        for row in rows:
            self.words[row["answer"]].update(_tokens(row))
        self.vocabulary = len({t for counts in self.words.values() for t in counts}) + 1

    def _score(self, answer, tokens):
        counts, total = self.words[answer], sum(self.words[answer].values())
        return log(self.answers[answer]) + sum(log((counts[t] + 1) / (total + self.vocabulary)) for t in tokens)

    def guess(self, row):
        tokens = _tokens(row)
        return max(self.answers, key=lambda answer: self._score(answer, tokens))


def text_only(train, test):
    """How far can the words of the question go without the image? Compared with always giving the most common answer."""
    by_type = defaultdict(list)
    for row in train:
        by_type[(row["family"], row["questionType"])].append(row)
    models = {key: _WordModel(rows) for key, rows in by_type.items()}
    tally = defaultdict(lambda: [0, 0, 0])  # tasks, right from the words, right from the most common answer
    for row in test:
        model = models.get((row["family"], row["questionType"]))
        if model is None:
            continue
        counts = tally[(row["family"], row["questionType"])]
        counts[0] += 1
        counts[1] += model.guess(row) == row["answer"]
        counts[2] += model.answers.most_common(1)[0][0] == row["answer"]
    flagged = [dict(family=f, questionType=k, tasks=n, textOnly=g, majority=m) for (f, k), (n, g, m) in sorted(tally.items())
               if g - m >= max(3, 0.25 * n)]
    return dict(tasks=sum(c[0] for c in tally.values()), textOnly=sum(c[1] for c in tally.values()),
                majority=sum(c[2] for c in tally.values()), flagged=flagged)


def labelling_sheet(tasks, runs, seed=0):
    """A blind sample of saved replies: question, answer key and reply, without the grader's verdict or the model."""
    pool = defaultdict(list)
    for run, result in _graded(runs):
        task = tasks.get(result["taskId"])
        if task and task.get("questionType") != "described-scene":
            pool[result["status"]].append((run, result, task))
    rng = random.Random(seed)
    picked = [item for status, n in SHEET_QUOTA.items() for item in rng.sample(pool[status], min(n, len(pool[status])))]
    rng.shuffle(picked)
    SHEETS.mkdir(parents=True, exist_ok=True)
    with (SHEETS / "labelling-sheet.csv").open("w", newline="", encoding="utf-8") as sheet:
        writer = csv.writer(sheet)
        writer.writerow(["item", "question", "instruction", "answer key", "reply", LABEL_COLUMN])
        for n, (_, result, task) in enumerate(picked, 1):
            writer.writerow([n, task["question"], answer_instruction(task), task["referenceAnswer"],
                             (result.get("prediction") or "").strip(), ""])
    key = [dict(item=n, model=run["model"], taskId=result["taskId"], grader=result["status"])
           for n, (run, result, _) in enumerate(picked, 1)]
    (SHEETS / "labelling-key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    return len(picked)


def kappa(first, second):
    """Cohen's kappa for two raters over the same items."""
    n = len(first)
    agreed = sum(a == b for a, b in zip(first, second)) / n
    left, right = Counter(first), Counter(second)
    chance = sum(left[label] * right[label] for label in left) / (n * n)
    return 1.0 if chance == 1 else (agreed - chance) / (1 - chance)


def compare_labels(path):
    key = {row["item"]: row["grader"] for row in json.loads((SHEETS / "labelling-key.json").read_text(encoding="utf-8"))}
    with open(path, newline="", encoding="utf-8-sig") as sheet:  # Excel adds a byte-order mark to UTF-8 CSV files
        rows = [row for row in csv.DictReader(sheet) if row[LABEL_COLUMN].strip()]
    person = [row[LABEL_COLUMN].strip().casefold() for row in rows]
    grader = [key[int(row["item"])] for row in rows]
    binary = lambda labels: ["correct" if label == "correct" else "not correct" for label in labels]
    pairs = list(zip(person, grader))
    return dict(items=len(rows), raters=1, agreed=sum(p == g for p, g in pairs), agreement=sum(p == g for p, g in pairs) / len(rows),
                kappa=kappa(person, grader), kappaCorrectVsNot=kappa(binary(person), binary(grader)),
                # The grader gave credit the person did not: the failure that would inflate a score.
                graderOnlyCredit=sum(g == "correct" != p for p, g in pairs),
                # The grader withheld a grade because the reply was not a bare answer: the cost of the format rule.
                formatRule=sum(g == "unscorable" != p for p, g in pairs),
                disagreements=[dict(item=int(r["item"]), person=p, grader=g) for r, p, g in zip(rows, person, grader) if p != g])


def save_human_check(result):
    """Store the human agreement in the audit report and its findings, without re-running the rest of the audit."""
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    report["humanCheck"] = result
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    FINDINGS.write_text(markdown(report), encoding="utf-8")
    return report


def _benchmark_row(name, tasks, results):
    metrics = run_metrics(tasks, results)
    return dict(name=name, correct=metrics["accuracy"]["correct"], tasks=len(tasks), unscorable=metrics["accuracy"]["unscorable"],
                pairs={k: [v["passed"], v["eligible"]] for k, v in metrics["pairs"].items()})


def benchmark_rules(tasks, runs):
    """The 16-diagram benchmark against rules that never look: always Yes, always No."""
    experiments = defaultdict(list)
    for task in tasks.values():
        if (task.get("configuration") or {}).get("mode") == CONTROLLED_MODE:
            experiments[task["experimentId"]].append(task)
    out = []
    for experiment, group in sorted(experiments.items(), key=lambda item: item[1][0]["seed"]):
        group.sort(key=lambda task: task["taskIndex"])
        rules = {answer: [dict(taskId=t["id"], status=score_answer(t, answer)[0]) for t in group] for answer in ("Yes", "No")}
        rows = [_benchmark_row(f"always {answer}", group, results) for answer, results in rules.items()]
        for run in sorted((r for r in runs if r["experimentId"] == experiment), key=lambda r: r["createdAt"]):
            row = _benchmark_row(run["model"], group, run["results"])
            by_task = {r["taskId"]: r.get("status") for r in run["results"]}
            row.update(date=run["createdAt"][:10],
                       sameAsAlwaysYes=all(by_task.get(r["taskId"]) == r["status"] for r in rules["Yes"]))
            rows.append(row)
        out.append(dict(set=group[0]["seed"], experiment=experiment, answers=dict(Counter(t["referenceAnswer"] for t in group)), rows=rows))
    return out


def study_rules():
    """Published studies against the best single fixed answer for each row's tasks, chosen with hindsight."""
    out = {}
    for name, path in STUDIES.items():
        if not path.is_file():
            continue
        study = json.loads(path.read_text(encoding="utf-8"))
        models = {}
        for model, total in study["totals"].items():
            rows = [row for row in study["rows"] if model in row["models"]]
            at_or_below = sum(row["models"][model]["correct"] <= row["majorityBaseline"] for row in rows)
            models[model] = dict(correct=total["correct"], attempted=total["attempted"], rows=len(rows), rowsAtOrBelow=at_or_below,
                                 fixedAnswer=sum(row["majorityBaseline"] for row in rows))
        out[name] = dict(title=study["title"], models=models)
    return out


def _read(split):
    path = TEACH / f"{split}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []


def run_audit():
    generated = _generate(Store(WORK / "store"))
    saved_tasks, runs = _saved()
    report = dict(stress=stress_test(generated), replay=replay(saved_tasks, runs),
                  benchmarkRules=benchmark_rules(saved_tasks, runs), studyRules=study_rules())
    train, test = _read("train"), _read("seen")
    report["textOnly"] = text_only(train, test) if train and test else None
    report["humanCheck"] = compare_labels(HUMAN_LABELS) if HUMAN_LABELS.is_file() else None
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    FINDINGS.write_text(markdown(report), encoding="utf-8")
    return report


def _table(outcome):
    lines = ["| Reply pattern | Correct | Incorrect | Unscorable |", "|---|---|---|---|"]
    return lines + [f"| {name} | {c.get('correct', 0)} | {c.get('incorrect', 0)} | {c.get('unscorable', 0)} |"
                    for name, c in outcome.items()]


def markdown(report):
    stress, saved, text = report["stress"], report["replay"], report["textOnly"]
    loose = saved["benchmarkLooseRule"]
    lines = ["# Trust Audit", "",
             "Can the grader be fooled, do saved grades reproduce, and can answers be guessed without the image?",
             "Re-run: `python -m backend.trust_audit`. Human check: label `trust-audit/labelling-sheet.csv` "
             "(see `trust-audit/HOW-TO-LABEL.md`), then run `python -m backend.trust_audit --kappa` on it.", "",
             "## 1. Tricky replies", "",
             f"{stress['cases']} generated tasks across {stress['questionTypes']} question types, plus the benchmark's own "
             "grading mode. Each was graded with clean right answers, replies that commit to no single answer, and right "
             "answers in the wrong format.", "",
             f"**Tricky replies graded correct: {len(stress['falseAccepts'])}.** "
             f"**Clean right answers not graded correct: {len(stress['cleanRejected'])}.**", "",
             "### Clean right answers (should all be correct)", ""] + _table(stress["outcome"]["clean"]) + [
             "", "### Tricky replies (none should be correct)", ""] + _table(stress["outcome"]["tricky"]) + [
             "", "### Right answer, wrong format (the rules mark these unscorable)", ""] + _table(stress["outcome"]["format"])
    if stress["falseAccepts"]:
        lines += ["", "### Tricky replies the grader accepted", "", "| Question type | Pattern | Reply |", "|---|---|---|"]
        shown = set()
        for f in stress["falseAccepts"]:
            if (f["questionType"], f["pattern"]) not in shown:
                shown.add((f["questionType"], f["pattern"]))
                lines.append(f"| {f['questionType']} | {f['pattern']} | `{f['reply'].replace(chr(10), ' / ')}` |")
    lines += ["", "## 2. Saved grades", "",
              f"All {saved['replies']} saved replies were graded again with today's grader: {saved['reproduced']} got the same "
              f"grade, {saved['changedCount']} changed, {saved['missingTask']} had no saved task.",
              f"On the 16-diagram benchmark, {loose.get('leading answer only', 0)} replies were graded from their leading Yes or "
              f"No; {loose.get('also names the opposite answer', 0)} of them also named the opposite answer.",
              f"Saved replies written entirely in bold: {loose.get('bold', 0)} ({loose.get('bold and correct', 0)} graded correct)."]
    lines += [f"- Changed: {c['questionType']} reply saved on {c['savedOn']} by {c['model']}: {c['saved']} then, {c['now']} now."
              for c in saved["changed"]]
    if text:
        flagged = ", ".join(f"{f['family']} / {f['questionType']} ({f['textOnly']} vs {f['majority']} of {f['tasks']})"
                            for f in text["flagged"]) or "none"
        lines += ["", "## 3. Guessing from the words alone", "",
                  f"A word-count model trained per question type on the {TEACH_STUDY} training questions, with no image, "
                  f"answered {text['textOnly']}/{text['tasks']} of the new-seed test questions. Always giving each type's most "
                  f"common answer gets {text['majority']}/{text['tasks']}.",
                  f"Question types where the words alone beat the most common answer by a wide margin: {flagged}."]
    return "\n".join(lines + _rule_lines(report) + _human_lines(report.get("humanCheck"))) + "\n"


def _human_lines(human):
    if not human:
        return []
    by_kind = Counter((d["person"], d["grader"]) for d in human["disagreements"])
    return ["## 5. A person against the grader", "",
            f"One person labelled the {human['items']} saved replies in `trust-audit/labelling-sheet.csv` without seeing the "
            f"grader's verdicts (`trust-audit/{HUMAN_LABELS.name}`). They agreed on {human['agreed']} of {human['items']}: "
            f"Cohen's kappa {human['kappa']:.2f}, and {human['kappaCorrectVsNot']:.2f} for correct against not correct.", "",
            f"**The grader gave credit the person did not: {human['graderOnlyCredit']} times.** "
            f"In {human['formatRule']} disagreements the grader marked unscorable a reply the person graded: the grader "
            "requires a bare answer, so most of these are the cost of the format rule rather than a misread answer.", "",
            "| Person | Grader | Replies |", "|---|---|---|"] + [
            f"| {person} | {grader} | {n} |" for (person, grader), n in sorted(by_kind.items(), key=lambda kv: -kv[1])] + [
            "", "One rater, labelling once; the labels were not revised after the comparison.", ""]


def _rule_lines(report):
    lines = ["", "## 4. Scores against rules that never look", "",
             "The 16-diagram benchmark has 12 Yes answers and 4 No, so always answering Yes scores 12/16 without reading a "
             "single picture. Its paired checks are what catch that: when an essential link fails, the answer flips to No, "
             "and a constant answer cannot follow it.", ""]
    for item in report["benchmarkRules"]:
        lines += [f"### Diagram set `{item['set']}`, experiment `{item['experiment'][:8]}`", "",
                  "| Who answered | Date | Correct | Same layout redrawn | Essential link fails | Backup link fails |",
                  "|---|---|---|---|---|---|"]
        for row in item["rows"]:
            pairs = [f"{a}/{b}" for a, b in (row["pairs"][k] for k in ("layout", "criticalFailure", "backupRoute"))]
            name = row["name"] + (" (graded exactly like always Yes)" if row.get("sameAsAlwaysYes") else "")
            lines.append(f"| {name} | {row.get('date', 'rule')} | {row['correct']}/{row['tasks']} | " + " | ".join(pairs) + " |")
        lines.append("")
    for item in report["studyRules"].values():
        lines += [f"### {item['title']}", "",
                  "The best fixed answer gives one answer to every task in a row (family, question type and difficulty), "
                  "picked with hindsight: no rule that ignores the picture can beat it.", "",
                  "| Model | Correct | Best fixed answer | Rows at or below it |", "|---|---|---|---|"]
        lines += [f"| {model} | {m['correct']}/{m['attempted']} | {m['fixedAnswer']}/{m['attempted']} | "
                  f"{m['rowsAtOrBelow']} of {m['rows']} |" for model, m in item["models"].items()]
        lines.append("")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--labels", action="store_true")
    parser.add_argument("--kappa", metavar="FILE")
    parser.add_argument("--save", action="store_true", help="with --kappa: store the result in the audit report")
    args = parser.parse_args()
    if args.kappa:
        result = compare_labels(args.kappa)
        print(json.dumps(result, indent=1))
        if args.save:
            save_human_check(result)
            print(f"Stored in {REPORT} and {FINDINGS}")
        return
    report = run_audit()
    stress = report["stress"]
    print(f"Tricky replies graded correct: {len(stress['falseAccepts'])}. Clean answers rejected: {len(stress['cleanRejected'])}.")
    print(f"Saved grades reproduced: {report['replay']['reproduced']}/{report['replay']['replies']}.")
    if args.labels:
        print(f"Labelling sheet: {labelling_sheet(*_saved())} replies in {SHEETS}")
    print(f"Report: {REPORT}\nFindings: {FINDINGS}")


if __name__ == "__main__":
    main()
