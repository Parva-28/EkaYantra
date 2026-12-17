"""Teach a Model: does fine-tuning on factory tasks help a small vision model on families it never saw?

    python -m backend.teach --export           # generate the frozen split, write the dataset and the manifest
    python -m backend.teach --grade FILE       # grade predictions.jsonl from the Kaggle notebook, write the report
    python -m backend.teach --key              # save the split's answer key, so a fresh clone can grade without the local store

The split and the success criteria are written to benchmarks/teach-v1.json before any training happens.
Training runs on a free Kaggle GPU with kaggle/teach_a_model.py; grading runs here with the project's own grader.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import re
import shutil

from .cross_family import SKILLS
from .evaluation import answer_instruction, score_answer
from .generation import FAMILY_QUESTION_TYPES
from .service import generate_experiment
from .storage import Store
from .understanding import wilson

ROOT = Path(__file__).resolve().parent.parent
STUDY = "teach-v1"
WORK = ROOT / ".runtime" / STUDY
DATASET = WORK / "dataset"
MANIFEST = ROOT / "benchmarks" / f"{STUDY}.json"
NOTEBOOK_SOURCE = ROOT / "kaggle" / "teach_a_model.py"
REPORT = ROOT / "submission" / "teach-results.json"
FINDINGS = ROOT / "submission" / "TEACH-A-MODEL-FINDINGS.md"
KEY = ROOT / "submission" / STUDY / "tasks.jsonl"  # the frozen split as grading needs it
EXAMPLES = ROOT / "public" / "teach-examples"
MODEL = "HuggingFaceTB/SmolVLM-500M-Instruct"

# One family per skill is never trained on, so a gain there can only come from transfer.
HELD_OUT = ("flowcharts", "solar-thermal", "air-stations", "electricity", "water-reports", "vehicle-blueprints")
TRAIN_PER_TYPE = 100
TRAIN_DIFFICULTIES = ("easy", "medium", "hard", "medium")
SEEN_TEST_PER_TYPE = 12
HELD_OUT_PER_FAMILY = 30
CHUNK = 25
CHARTQA = dict(dataset="HuggingFaceM4/ChartQA", split="test", questions="human-written", sample=250, seed=0)
SPLITS = ("seen", "held-out", "real-charts")
PREREGISTRATION = dict(
    hypothesis="LoRA fine-tuning on verified factory tasks raises accuracy on task families that were never trained on.",
    primary="Held-out-family accuracy, tuned vs base, on the same tasks (exact McNemar test, two-sided).",
    success="Tuned is at least 5 percentage points above base on held-out families and McNemar p < 0.05.",
    secondary=["Seen-family accuracy on new seeds (expected to rise; a sanity check, not the claim).",
               "ChartQA human-written test charts with relaxed accuracy (5% numeric tolerance): real images, no factory style."],
    harm="A drop of more than 2 points on ChartQA counts as harm and is reported as such.",
    null="Any other outcome is reported as no measured transfer, with the same tables.",
    scoring="Unscorable replies count as not correct, as in every other study in this project.",
)


def skill(family):
    return SKILLS.get(family, "Read technical drawings")


def prompt_for(task):
    return "\n\n".join((task["question"], task["assumptions"], answer_instruction(task)))


def _batch(store, family, kind, difficulty, count, tag):
    tasks = []
    for start in range(0, count, CHUNK):
        n = min(CHUNK, count - start)
        config = dict(name=f"Teach a Model · {tag} · {family} · {kind}", family=family, questionType=kind,
                      difficulty=difficulty, taskCount=n, seed=f"{STUDY}-{tag}-{family}-{kind}-{start}")
        record = generate_experiment(store, config, f"{STUDY}:{tag}:{family}:{kind}:{start}:{difficulty}")
        tasks += store.tasks(record["id"])
    return tasks


def _split_counts(kinds):
    base, extra = divmod(HELD_OUT_PER_FAMILY, len(kinds))
    return [base + (i < extra) for i in range(len(kinds))]


def build(store):
    rows = defaultdict(list)
    for family, kinds in FAMILY_QUESTION_TYPES.items():
        if family in HELD_OUT:
            for kind, count in zip(kinds, _split_counts(kinds)):
                rows["held-out"] += _batch(store, family, kind, "medium", count, "held-out")
            continue
        for kind in kinds:
            per = TRAIN_PER_TYPE // len(TRAIN_DIFFICULTIES)
            for index, difficulty in enumerate(TRAIN_DIFFICULTIES):
                rows["train"] += _batch(store, family, kind, difficulty, per, f"train{index}")
            rows["seen"] += _batch(store, family, kind, "medium", SEEN_TEST_PER_TYPE, "seen")
    return rows


def _spec_key(task):
    return sha256(json.dumps(task["diagram"], sort_keys=True).encode()).hexdigest()


def drop_overlap(rows):
    """Remove test tasks whose data or picture also appears in training, so no test answer was seen."""
    train_specs = {_spec_key(t) for t in rows["train"]}
    train_images = {t["imageSha256"] for t in rows["train"]}
    dropped = Counter()
    for split in ("seen", "held-out"):
        kept = []
        for task in rows[split]:
            if _spec_key(task) in train_specs or task["imageSha256"] in train_images:
                dropped[split] += 1
            else:
                kept.append(task)
        rows[split] = kept
    return dict(dropped)


def _row(task, split):
    return dict(id=task["id"], split=split, family=task["family"], questionType=task["questionType"],
                skill=skill(task["family"]), prompt=prompt_for(task), answer=str(task["referenceAnswer"]),
                image=f"images/{task['id']}.png", imageSha256=task["imageSha256"])


def fingerprint(rows):
    key = {split: sorted([t["id"], t["imageSha256"], str(t["referenceAnswer"])] for t in tasks)
           for split, tasks in sorted(rows.items())}
    return sha256(json.dumps(key).encode()).hexdigest()


def notebook(source: str) -> dict:
    """Turn the '# %%' script into a Jupyter notebook Kaggle can import."""
    cells = []
    for block in re.split(r"^# %%.*$", source, flags=re.M):
        block = block.strip("\n")
        if not block.strip():
            continue
        if block.lstrip().startswith('"""') and block.rstrip().endswith('"""') and block.count('"""') == 2:
            text = block.strip().strip('"').strip("\n")
            cells.append(dict(cell_type="markdown", metadata={}, source=text.splitlines(keepends=True)))
        else:
            cells.append(dict(cell_type="code", metadata={}, execution_count=None, outputs=[],
                              source=block.splitlines(keepends=True)))
    return dict(cells=cells, metadata=dict(kernelspec=dict(name="python3", display_name="Python 3", language="python"),
                                           language_info=dict(name="python")), nbformat=4, nbformat_minor=5)


def export():
    if MANIFEST.exists():  # task ids are random, so exporting again would be a different study
        raise SystemExit(f"{MANIFEST} is the pre-registered split; delete it only to start a new study.")
    store = Store(WORK / "store")
    rows = build(store)
    dropped = drop_overlap(rows)
    if DATASET.exists():
        shutil.rmtree(DATASET)
    (DATASET / "images").mkdir(parents=True)
    for split, tasks in rows.items():
        with (DATASET / f"{split}.jsonl").open("w", encoding="utf-8") as out:
            for task in tasks:
                shutil.copyfile(store.images / f"{task['id']}.png", DATASET / "images" / f"{task['id']}.png")
                out.write(json.dumps(_row(task, split)) + "\n")
    source = NOTEBOOK_SOURCE.read_text(encoding="utf-8")
    (DATASET / "teach_a_model.ipynb").write_text(json.dumps(notebook(source), indent=1), encoding="utf-8")
    counts = {split: len(tasks) for split, tasks in rows.items()}
    body = dict(study=STUDY, created=date.today().isoformat(), model=MODEL, heldOutFamilies=list(HELD_OUT),
                trainedFamilies=sorted(set(FAMILY_QUESTION_TYPES) - set(HELD_OUT)), counts=counts,
                droppedForOverlap=dropped, trainDifficulties=list(TRAIN_DIFFICULTIES), testDifficulty="medium",
                seeds=f"{STUDY}-<split>-<family>-<questionType>-<offset>", chartqa=CHARTQA,
                preregistration=PREREGISTRATION, fingerprint=fingerprint(rows))
    MANIFEST.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    archive = shutil.make_archive(str(WORK / f"ekayantra-{STUDY}"), "zip", DATASET)
    size = Path(archive).stat().st_size / 2**20
    print(f"Tasks: {counts}. Dropped for overlap with training: {dropped or 'none'}.")
    print(f"Manifest: {MANIFEST}\nUpload to Kaggle as a dataset: {archive} ({size:.0f} MB)")


def _number(text):
    text = text.strip().replace(",", "").rstrip("%").strip()
    try:
        return float(text)
    except ValueError:
        return None


def relaxed_match(reply, labels):
    """ChartQA's relaxed accuracy: numbers within 5%, everything else an exact case-insensitive match."""
    reply = (reply or "").strip().strip(".").strip()
    for label in labels:
        expected, got = _number(str(label)), _number(reply)
        if expected is not None and got is not None:
            if got == expected or (expected != 0 and abs(got - expected) <= 0.05 * abs(expected)):
                return True
        elif reply.casefold() == str(label).strip().casefold():
            return True
    return False


def mcnemar(base, tuned):
    """Exact two-sided McNemar test on paired right/wrong outcomes."""
    b = sum(x and not y for x, y in zip(base, tuned))
    c = sum(y and not x for x, y in zip(base, tuned))
    n = b + c
    if n == 0:
        return dict(baseOnly=b, tunedOnly=c, p=1.0)
    tail = sum(comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n
    return dict(baseOnly=b, tunedOnly=c, p=min(1.0, 2 * tail))


def _summary(outcomes):
    correct = sum(status == "correct" for status in outcomes)
    low, high = wilson(correct, len(outcomes))
    return dict(n=len(outcomes), correct=correct, unscorable=sum(status == "unscorable" for status in outcomes),
                accuracy=correct / len(outcomes) if outcomes else None, interval=[low, high])


def floor(tasks):
    """Accuracy of always giving each question type's most common answer: the score a guesser gets for free."""
    by_type = defaultdict(Counter)
    for task in tasks:
        by_type[(task["family"], task["questionType"])][str(task["referenceAnswer"]).casefold()] += 1
    return sum(max(c.values()) for c in by_type.values()) / len(tasks) if tasks else None


HABIT_SHARE = 0.7  # a model giving one reply to this share of a family's questions is not reading the pictures


def habit(replies, statuses):
    """A model's most common reply on a set of questions, how often it gave it, and how many replies were unscorable."""
    counts = Counter((reply or "").strip().rstrip(".").strip() for reply in replies)
    reply, times = counts.most_common(1)[0]
    return dict(reply=reply, share=times / len(replies), unscorable=sum(status == "unscorable" for status in statuses))


def reading(families):
    """How many held-out families each model answered mostly with one fixed reply, and which ones it never answered in format."""
    def count(model):
        return sum(entry["habits"][model]["share"] >= HABIT_SHARE for entry in families.values())

    unanswered = [f for f, entry in families.items()
                  if all(entry["habits"][m]["unscorable"] == entry[m]["n"] for m in ("base", "tuned"))]
    return dict(threshold=HABIT_SHARE, families=len(families), fixedBase=count("base"), fixedTuned=count("tuned"),
                neverInFormat=unanswered)


def examples(tasks, replies, outcomes, split="held-out", gains=4, losses=2):
    """Tasks whose answer the fine-tuning changed, with their pictures copied for the results page."""
    base, tuned = outcomes.get((split, "base"), {}), outcomes.get((split, "tuned"), {})
    shared = sorted(set(base) & set(tuned))
    changed = dict(gain=[i for i in shared if base[i] != "correct" and tuned[i] == "correct"],
                   loss=[i for i in shared if base[i] == "correct" and tuned[i] != "correct"])
    picked = []
    for wanted, limit in (("gain", gains), ("loss", losses)):
        seen_families = set()
        for i in changed[wanted]:  # one per family, so the examples are not all the same kind of picture
            if len(seen_families) >= limit:
                break
            if tasks[i]["family"] in seen_families:
                continue
            seen_families.add(tasks[i]["family"])
            picked.append(dict(id=i, change=wanted, family=tasks[i]["family"], question=tasks[i]["question"],
                               answer=str(tasks[i]["referenceAnswer"]), baseReply=replies[(split, "base", i)],
                               tunedReply=replies[(split, "tuned", i)], image=f"/teach-examples/{i}.png"))
    images = WORK / "store" / "images"
    if not images.is_dir():  # a fresh clone: the committed example pictures stay as they are
        return picked
    if EXAMPLES.exists():
        shutil.rmtree(EXAMPLES)
    EXAMPLES.mkdir(parents=True)
    for example in picked:
        shutil.copyfile(images / f"{example['id']}.png", EXAMPLES / f"{example['id']}.png")
    return picked


def training(path):
    info_path = Path(path).with_name("run_info.json")
    if not info_path.is_file():
        return None
    info = json.loads(info_path.read_text(encoding="utf-8"))
    return dict(gpu=info.get("gpu"), minutes=info.get("train_minutes"), smoke=info.get("smoke"), lora=info.get("lora"),
                settings=info.get("train"), counts=info.get("counts"),
                loss=[[entry.get("step"), entry["loss"]] for entry in info.get("log", []) if "loss" in entry])


TEST_FIELDS = ("question", "configuration", "misconceptionAnswers")


def write_key():
    """Save what grading needs from every task of the frozen split, so a fresh clone can grade without the local store."""
    store = {t["id"]: t for t in Store(WORK / "store").tasks()}
    KEY.parent.mkdir(parents=True, exist_ok=True)
    with KEY.open("w", encoding="utf-8", newline="\n") as out:
        for split in ("train", "seen", "held-out"):
            for line in (DATASET / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
                task = store[json.loads(line)["id"]]
                row = dict(id=task["id"], split=split, family=task["family"], questionType=task["questionType"],
                           referenceAnswer=task["referenceAnswer"], imageSha256=task["imageSha256"])
                if split != "train":
                    row.update({field: task.get(field) for field in TEST_FIELDS})
                out.write(json.dumps(row, sort_keys=True) + "\n")
    print(f"Answer key: {KEY}")


def _tasks(body):
    """Tasks from the local store when it exists, otherwise from the committed answer key, checked against the manifest."""
    if (WORK / "store" / "ekayantra.sqlite3").is_file():
        return {t["id"]: t for t in Store(WORK / "store").tasks()}
    rows = [json.loads(line) for line in KEY.read_text(encoding="utf-8").splitlines()]
    by_split = defaultdict(list)
    for row in rows:
        by_split[row["split"]].append(row)
    if fingerprint(by_split) != body["fingerprint"]:
        raise SystemExit(f"{KEY} does not match the split fingerprint in {MANIFEST}.")
    return {row["id"]: row for row in rows}


def grade(path):
    body = json.loads(MANIFEST.read_text(encoding="utf-8"))
    tasks = _tasks(body)
    outcomes = defaultdict(dict)  # (split, model) -> id -> status
    replies = {}
    families = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        split, model = row["split"], row["model"]
        if split == "real-charts":
            status = "correct" if relaxed_match(row["reply"], row["labels"]) else "incorrect"
        else:
            status = score_answer(tasks[row["id"]], row["reply"] or "")[0]
            families[row["id"]] = tasks[row["id"]]["family"]
        outcomes[(split, model)][row["id"]] = status
        replies[(split, model, row["id"])] = row["reply"]
    results = {}
    for split in SPLITS:
        base, tuned = outcomes.get((split, "base"), {}), outcomes.get((split, "tuned"), {})
        shared = sorted(set(base) & set(tuned))
        if not shared:
            continue
        b = [base[i] for i in shared]
        t = [tuned[i] for i in shared]
        entry = dict(base=_summary(b), tuned=_summary(t),
                     test=mcnemar([s == "correct" for s in b], [s == "correct" for s in t]))
        if split != "real-charts":
            entry["floor"] = floor([tasks[i] for i in shared])
            per_family = defaultdict(lambda: ([], [], [], []))  # base and tuned grades, then base and tuned replies
            for i in shared:
                per_family[families[i]][0].append(base[i])
                per_family[families[i]][1].append(tuned[i])
                per_family[families[i]][2].append(replies[(split, "base", i)])
                per_family[families[i]][3].append(replies[(split, "tuned", i)])
            entry["families"] = {f: dict(base=_summary(x), tuned=_summary(y), habits=dict(base=habit(rx, x), tuned=habit(ry, y)))
                                 for f, (x, y, rx, ry) in sorted(per_family.items())}
            entry["reading"] = reading(entry["families"])
        results[split] = entry
    verdict = _verdict(results)
    split_facts = {key: body[key] for key in ("created", "counts", "heldOutFamilies", "trainedFamilies", "chartqa")}
    report = dict(study=STUDY, model=MODEL, fingerprint=body["fingerprint"], preregistration=body["preregistration"],
                  **split_facts, results=results, verdict=verdict, examples=examples(tasks, replies, outcomes),
                  training=training(path))
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    FINDINGS.write_text(markdown(report), encoding="utf-8")
    print(verdict["summary"])
    print(f"Report: {REPORT}\nFindings: {FINDINGS}")


def _gain(entry):
    return (entry["tuned"]["accuracy"] - entry["base"]["accuracy"]) * 100


def _verdict(results):
    held = results.get("held-out")
    if not held:
        return dict(transfer=None, harm=None, summary="No held-out predictions were found.")
    transfer = _gain(held) >= 5 and held["test"]["p"] < 0.05
    real = results.get("real-charts")
    harm = None if not real else _gain(real) < -2
    summary = (f"Held-out families: {_gain(held):+.1f} points (p = {held['test']['p']:.3g}). "
               + ("Transfer shown, by the pre-registered rule." if transfer else "No measured transfer by the pre-registered rule."))
    if real:
        summary += f" ChartQA real charts: {_gain(real):+.1f} points" + (" (harm)." if harm else ".")
    return dict(transfer=transfer, harm=harm, summary=summary)


def _pct(summary):
    low, high = summary["interval"]
    return f"{summary['correct']}/{summary['n']} ({summary['accuracy']:.0%}, {low:.0%}–{high:.0%})"


def _reading_lines(held, seen=None):
    read, families = held["reading"], held["families"]
    lines = ["", "## What the replies show", "",
             f"On {read['fixedBase']} of {read['families']} held-out families the base model gave one reply to at least "
             f"{read['threshold']:.0%} of the questions; the tuned model did so on {read['fixedTuned']}. A model that gives the "
             "same answer to most questions is guessing, not reading the picture, so a change in its score there mostly "
             "reflects which answer it settled on."
             + (f" On the trained families, by contrast, the base model did so on {seen['reading']['fixedBase']} of "
                f"{seen['reading']['families']} and the tuned model on {seen['reading']['fixedTuned']}: there it learned to "
                "read the pictures." if seen and seen.get("reading") else ""), "",
             "| Family | Base's most common reply | Tuned's most common reply | Unscorable (base / tuned) |",
             "|---|---|---|---|"]
    for family, entry in families.items():
        b, t = entry["habits"]["base"], entry["habits"]["tuned"]
        lines.append(f"| {family} | `{b['reply']}` ({b['share']:.0%}) | `{t['reply']}` ({t['share']:.0%}) "
                     f"| {b['unscorable']} / {t['unscorable']} |")
    for family in read["neverInFormat"]:
        lines += ["", f"Every reply on {family} ignored the requested answer format (for example "
                      f"`{families[family]['habits']['tuned']['reply']}`), so that family scores zero for both models "
                      "and cannot move either way."]
    return lines


def markdown(report):
    names = {"seen": "Seen families, new seeds", "held-out": "Held-out families (never trained on)",
             "real-charts": "ChartQA real charts (human-written questions)"}
    lines = ["# Teach a Model: findings", "", f"Model: `{report['model']}`, LoRA fine-tuned on verified factory tasks.",
             f"Split fingerprint: `{report['fingerprint']}` (benchmarks/{STUDY}.json, written before training).", "",
             f"**{report['verdict']['summary']}**", "",
             "| Test set | Base | Tuned | Change | McNemar p | Guessing floor |", "|---|---|---|---|---|---|"]
    for split, entry in report["results"].items():
        guess = f"{entry['floor']:.0%}" if entry.get("floor") is not None else "n/a"
        lines.append(f"| {names[split]} | {_pct(entry['base'])} | {_pct(entry['tuned'])} | {_gain(entry):+.1f} pts "
                     f"| {entry['test']['p']:.3g} | {guess} |")
    held = report["results"].get("held-out", {}).get("families", {})
    if held:
        lines += ["", "## Held-out families", "", "| Family | Base | Tuned |", "|---|---|---|"]
        lines += [f"| {family} | {_pct(e['base'])} | {_pct(e['tuned'])} |" for family, e in held.items()]
        lines += _reading_lines(report["results"]["held-out"], report["results"].get("seen"))
    pre = report["preregistration"]
    lines += ["", "## Pre-registered rule", "", f"- Success: {pre['success']}", f"- Harm: {pre['harm']}",
              f"- Otherwise: {pre['null']}", f"- Scoring: {pre['scoring']}", "",
              "Intervals are 95% Wilson intervals. Unscorable replies count as not correct. The guessing floor is the score "
              "of always giving each question type's most common answer."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--export", action="store_true")
    group.add_argument("--grade", metavar="PREDICTIONS")
    group.add_argument("--key", action="store_true")
    args = parser.parse_args()
    if args.export:
        export()
    elif args.key:
        write_key()
    else:
        grade(args.grade)


if __name__ == "__main__":
    main()
