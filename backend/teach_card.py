"""Dataset card for the Teach a Model split: what is in it and how clean it is, measured from the exported files.

    python -m backend.teach_card    # after `python -m backend.teach --export`; writes the card as JSON and Markdown
"""
from collections import Counter, defaultdict
import json
import re
import sqlite3

from PIL import Image

from .storage import Store
from .teach import DATASET, HELD_OUT, MANIFEST, ROOT, WORK, _spec_key, floor

CARD = ROOT / "submission" / "teach-dataset-card.json"
CARD_MARKDOWN = ROOT / "submission" / "TEACH-DATASET-CARD.md"
FACTORY_SPLITS = ("train", "seen", "held-out")
# A question type is lopsided when its most common training answer is this far above an even split of its answers:
# then always giving that answer pays, and a model can learn the habit instead of the skill.
LOPSIDED_MARGIN = 0.2


def answer_format(answer):
    text = str(answer).strip()
    if text.casefold() in ("yes", "no"):
        return "Yes / No"
    if re.fullmatch(r"[A-Ea-e]", text):
        return "Letter"
    if re.fullmatch(r"-?\d+(\.\d+)?", text):
        return "Number"
    return "Word or label"


def balance(tasks):
    """Per question type: how many tasks, how many different answers, and the share of the most common one."""
    by_type = defaultdict(Counter)
    for task in tasks:
        by_type[(task["family"], task["questionType"])][str(task["referenceAnswer"])] += 1
    rows = []
    for (family, kind), answers in sorted(by_type.items()):
        top, count = answers.most_common(1)[0]
        total = sum(answers.values())
        rows.append(dict(family=family, questionType=kind, tasks=total, distinctAnswers=len(answers),
                         topAnswer=top, topShare=round(count / total, 3)))
    return rows


def lopsided(row):
    return row["topShare"] - 1 / row["distinctAnswers"] >= LOPSIDED_MARGIN


def duplicates(tasks):
    """Training tasks that repeat another training task's image or data. Each repeat beyond the first counts once."""
    images = Counter(t["imageSha256"] for t in tasks)
    data = Counter(_spec_key(t) for t in tasks)
    repeated = [t for t in tasks if images[t["imageSha256"]] > 1 or data[_spec_key(t)] > 1]
    return dict(images=sum(n - 1 for n in images.values()), data=sum(n - 1 for n in data.values()),
                where=dict(Counter(f"{t['family']} / {t['questionType']}" for t in repeated)))


def _read(split):
    path = DATASET / f"{split}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _split_summary(tasks):
    return dict(tasks=len(tasks), families=len({t["family"] for t in tasks}),
                questionTypes=len({(t["family"], t["questionType"]) for t in tasks}),
                difficulty=dict(Counter(t["difficulty"] for t in tasks)),
                answerFormats=dict(Counter(answer_format(t["referenceAnswer"]) for t in tasks)),
                guessingFloor=round(floor(tasks), 3), uniqueImages=len({t["imageSha256"] for t in tasks}),
                uniqueData=len({_spec_key(t) for t in tasks}))


def _overlap(train, test):
    return dict(images=len({t["imageSha256"] for t in train} & {t["imageSha256"] for t in test}),
                data=len({_spec_key(t) for t in train} & {_spec_key(t) for t in test}))


def _verification(tasks):
    checkers = defaultdict(set)
    for task in tasks:
        check = task["answerVerification"]
        checkers[task["family"]].add(f"{check['primaryLabel']} + {check['independentLabel']}")
    return dict(verified=sum(t["verificationStatus"] == "verified" for t in tasks),
                solversAgreed=sum(bool(t["answerVerification"].get("agreed")) for t in tasks),
                total=len(tasks), checkersByFamily={family: sorted(pairs) for family, pairs in sorted(checkers.items())})


def _images(rows):
    sizes, total = Counter(), 0
    for row in rows:
        path = DATASET / row["image"]
        total += path.stat().st_size
        with Image.open(path) as image:
            sizes[f"{image.width}x{image.height}"] += 1
    return dict(count=len(rows), megabytes=round(total / 2 ** 20, 1), commonSizes=dict(sizes.most_common(5)))


def _rejections():
    with sqlite3.connect(WORK / "store" / "ekayantra.sqlite3") as db:
        return db.execute("SELECT COUNT(*) FROM rejections").fetchone()[0]


def build_card():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    store = {t["id"]: t for t in Store(WORK / "store").tasks()}
    rows = {split: _read(split) for split in FACTORY_SPLITS}
    tasks = {split: [store[row["id"]] for row in items] for split, items in rows.items()}
    every = [task for items in tasks.values() for task in items]
    train_balance = balance(tasks["train"])
    return dict(
        study=manifest["study"], created=manifest["created"], fingerprint=manifest["fingerprint"],
        heldOutFamilies=list(HELD_OUT), splits={split: _split_summary(items) for split, items in tasks.items()},
        overlapWithTraining={split: _overlap(tasks["train"], tasks[split]) for split in ("seen", "held-out")},
        droppedForOverlap=manifest["droppedForOverlap"], verification=_verification(every),
        rejectedBatches=_rejections(), images=_images([row for items in rows.values() for row in items]),
        duplicatesInTraining=duplicates(tasks["train"]),
        trainBalance=train_balance, lopsided=[row for row in train_balance if lopsided(row)],
        licence=dict(factory="Generated by EkaYantra from synthetic data; no real people, places or records.",
                     repository="No licence file in the repository yet: choose one before sharing the data.",
                     chartqa=f"{manifest['chartqa']['dataset']} is used only for testing, under its own licence."),
    )


def _pct(value):
    return f"{100 * value:.0f}%"


def markdown(card):
    s, v = card["splits"], card["verification"]
    lines = ["# Teach a Model: dataset card", "",
             f"Split `{card['study']}`, frozen on {card['created']}. Fingerprint `{card['fingerprint']}`.", "",
             "| Split | Tasks | Families | Question types | Guessing floor | Unique images |", "|---|---|---|---|---|---|"]
    names = {"train": "Training", "seen": "Test: trained families, new seeds", "held-out": "Test: held-out families"}
    lines += [f"| {names[k]} | {e['tasks']} | {e['families']} | {e['questionTypes']} | {_pct(e['guessingFloor'])} "
              f"| {e['uniqueImages']} |" for k, e in s.items()]
    overlap = card["overlapWithTraining"]
    lines += ["", "## How clean it is", "",
              f"- **Verified:** {v['verified']}/{v['total']} tasks; both independent solvers agreed on {v['solversAgreed']}/{v['total']}.",
              f"- **Rejected batches while generating:** {card['rejectedBatches']}.",
              f"- **Leakage:** {card['droppedForOverlap'].get('seen', 0)} test tasks were dropped because their data or image "
              f"also appeared in training. Remaining overlap with training: new-seed tests {overlap['seen']['images']} images / "
              f"{overlap['seen']['data']} data, held-out tests {overlap['held-out']['images']} / {overlap['held-out']['data']}.",
              f"- **Repeats inside training:** {card['duplicatesInTraining']['images']} repeated images and "
              f"{card['duplicatesInTraining']['data']} repeated data among {s['train']['tasks']} tasks "
              f"({', '.join(card['duplicatesInTraining']['where']) or 'none'}). Kept: the split was frozen before training.",
              f"- **Held-out families** (never in training): {', '.join(card['heldOutFamilies'])}.",
              f"- **Images:** {card['images']['count']} PNGs, {card['images']['megabytes']} MB.", "",
              "## Training mix", "",
              "Difficulty: " + ", ".join(f"{k} {n}" for k, n in s["train"]["difficulty"].items()) + ".",
              "Answer formats: " + ", ".join(f"{k} {n}" for k, n in s["train"]["answerFormats"].items()) + ".", "",
              f"## Answer balance ({len(card['lopsided'])} lopsided question types)", "",
              f"A question type is lopsided when its most common answer is at least {_pct(LOPSIDED_MARGIN)} above an even split "
              "of its answers (a two-answer type at 51/49 is balanced).", "",
              "| Family | Question type | Tasks | Different answers | Most common | Share |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['family']} | {r['questionType']} | {r['tasks']} | {r['distinctAnswers']} | {r['topAnswer']} | "
              f"{_pct(r['topShare'])}{' ⚠' if lopsided(r) else ''} |" for r in card["trainBalance"]]
    lines += ["", "## Checkers", ""]
    lines += [f"- {family}: {', '.join(pairs)}" for family, pairs in card["verification"]["checkersByFamily"].items()]
    lines += ["", "## Licence and provenance", ""] + [f"- {text}" for text in card["licence"].values()]
    lines += ["", "## Limitations", "",
              "- Synthetic images: each family has one drawing style, so a model can learn the style along with the skill.",
              "- Tests use medium difficulty only; training mixes easy, medium and hard.",
              "- The guessing floor shows how far answer habits alone go; compare every score with it.", "",
              "Reproduce: `python -m backend.teach --export`, then `python -m backend.teach_card`."]
    return "\n".join(lines) + "\n"


def main():
    card = build_card()
    CARD.write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    CARD_MARKDOWN.write_text(markdown(card), encoding="utf-8")
    print(f"{card['splits']['train']['tasks']} training tasks, {len(card['lopsided'])} lopsided question types.")
    print(f"Card: {CARD}\nMarkdown: {CARD_MARKDOWN}")


if __name__ == "__main__":
    main()
