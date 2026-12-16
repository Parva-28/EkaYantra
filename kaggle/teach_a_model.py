# %%
"""
# EkaYantra · Teach a Model (teach-v1)

Does LoRA fine-tuning on EkaYantra's verified tasks help SmolVLM-500M on task families it never saw?

The split and the success rule were fixed in `benchmarks/teach-v1.json` before training. This notebook:

1. answers every test task with the **base** model,
2. LoRA fine-tunes the model on the training split,
3. answers the same test tasks with the **tuned** model,
4. writes `predictions.jsonl`. Grading happens in the repo with the project's own grader:
   `python -m backend.teach --grade predictions.jsonl`.

**Kaggle settings:** Accelerator **GPU T4 x2** (or P100), **Internet on** (needs a phone-verified account),
and add the uploaded `ekayantra-teach-v1` dataset with **Add Input**.

**Run order:** leave `SMOKE = True` and choose **Run all** (a few minutes, catches setup errors). Then set
`SMOKE = False` and choose **Save Version → Save & Run All** so the full run continues in the background.
Download `predictions.jsonl` from the version's **Output** tab when it finishes.
"""

# %%
import subprocess
import sys

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers>=4.49", "peft>=0.13",
                "accelerate", "datasets", "num2words"], check=True)

# %%
import os; os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # one GPU: the trainer's two-GPU split cannot run SmolVLM
SMOKE = True  # first run: tiny subsets. Set to False for the real run.

MODEL = "HuggingFaceTB/SmolVLM-500M-Instruct"
LORA = dict(r=16, lora_alpha=32, lora_dropout=0.05,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
TRAIN = dict(epochs=1, lr=1e-4, batch=2, accum=8, warmup=20)
MAX_NEW_TOKENS = 24
GEN_BATCH = 8
CHARTQA_N, CHARTQA_SEED = 250, 0

# %%
from glob import glob
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import time

import torch
from PIL import Image

found = glob("/kaggle/input/**/train.jsonl", recursive=True)
DATA = Path(os.environ.get("TEACH_DATA") or Path(found[0]).parent)
OUT = Path(os.environ.get("TEACH_OUT", "/kaggle/working"))
OUT.mkdir(parents=True, exist_ok=True)
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
DTYPE = torch.float16 if DEVICE == "cuda" else torch.float32
assert torch.cuda.device_count() <= 1, "Two GPUs are visible: stop the session with the power button, then Run All."
print("data:", DATA, "| device:", DEVICE, torch.cuda.get_device_name(0) if DEVICE == "cuda" else "")


def read(name):
    return [json.loads(line) for line in (DATA / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]


train, seen, held = read("train"), read("seen"), read("held-out")
for item in train + seen + held:  # every picture must be the verified one
    assert sha256((DATA / item["image"]).read_bytes()).hexdigest() == item["imageSha256"], item["id"]
random.Random(0).shuffle(train)
if SMOKE:
    train, seen, held, CHARTQA_N = train[:16], seen[:8], held[:8], 8
print(f"train {len(train)} | seen {len(seen)} | held-out {len(held)}")

# %%
from datasets import load_dataset

chartqa = load_dataset("HuggingFaceM4/ChartQA", split="test")
names = chartqa.features["human_or_machine"].names
human = names.index("human") if "human" in names else 0
pool = [i for i, kind in enumerate(chartqa["human_or_machine"]) if kind == human]
pick = sorted(random.Random(CHARTQA_SEED).sample(pool, CHARTQA_N))
real = [dict(id=f"chartqa-{i}", split="real-charts", labels=list(chartqa[i]["label"]), pil=chartqa[i]["image"],
             prompt=chartqa[i]["query"] + "\n\nAnswer with a single word or number.") for i in pick]
print(f"ChartQA human-written test questions: {len(pool)} available, {len(real)} sampled")

# %%
from transformers import AutoProcessor

try:
    from transformers import AutoModelForImageTextToText as AutoVLM
except ImportError:
    from transformers import AutoModelForVision2Seq as AutoVLM

processor = AutoProcessor.from_pretrained(MODEL)
model = AutoVLM.from_pretrained(MODEL, torch_dtype=DTYPE).to(DEVICE)


def chat(prompt, answer=None):
    messages = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}]
    if answer is not None:
        messages.append({"role": "assistant", "content": [{"type": "text", "text": answer}]})
    return processor.apply_chat_template(messages, add_generation_prompt=answer is None)


def picture(item):
    return (item["pil"] if "pil" in item else Image.open(DATA / item["image"])).convert("RGB")


def encode(texts, items, side):
    processor.tokenizer.padding_side = side
    return processor(text=texts, images=[[picture(i)] for i in items], return_tensors="pt", padding=True)


@torch.no_grad()
def answer_all(net, items, label):
    net.eval()
    rows = []
    for start in range(0, len(items), GEN_BATCH):
        chunk = items[start:start + GEN_BATCH]
        inputs = encode([chat(i["prompt"]) for i in chunk], chunk, "left").to(DEVICE)
        inputs["pixel_values"] = inputs["pixel_values"].to(DTYPE)
        output = net.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False)
        replies = processor.batch_decode(output[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        for item, reply in zip(chunk, replies):
            row = dict(id=item["id"], split=item["split"], model=label, reply=reply.strip())
            if "labels" in item:
                row["labels"] = item["labels"]
            rows.append(row)
    return rows


tests = seen + held + real
started = time.time()
predictions = answer_all(model, tests, "base")
print(f"base answered {len(predictions)} in {time.time() - started:.0f}s; sample:", predictions[:3])

# %%
from peft import LoraConfig, get_peft_model
from transformers import Trainer, TrainingArguments


def collate(items):
    """Train only on the answer: prompt, image and padding tokens get label -100."""
    full = encode([chat(i["prompt"], i["answer"]) for i in items], items, "right")
    prompt = encode([chat(i["prompt"]) for i in items], items, "right")
    labels = full["input_ids"].clone()
    for row, length in enumerate(prompt["attention_mask"].sum(dim=1).tolist()):
        labels[row, :length] = -100
    labels[full["attention_mask"] == 0] = -100
    full["labels"] = labels
    return full


model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
model.enable_input_require_grads()
tuned = get_peft_model(model, LoraConfig(**LORA, task_type="CAUSAL_LM"))
for parameter in tuned.parameters():
    if parameter.requires_grad:
        parameter.data = parameter.data.float()  # fp32 adapters so fp16 mixed precision can unscale gradients
tuned.print_trainable_parameters()

args = TrainingArguments(output_dir=str(OUT / "trainer"), num_train_epochs=TRAIN["epochs"],
                         per_device_train_batch_size=TRAIN["batch"], gradient_accumulation_steps=TRAIN["accum"],
                         learning_rate=TRAIN["lr"], warmup_steps=TRAIN["warmup"], lr_scheduler_type="cosine",
                         logging_steps=10, save_strategy="no", fp16=DEVICE == "cuda", report_to="none",
                         remove_unused_columns=False, dataloader_num_workers=2, seed=0,
                         max_steps=2 if SMOKE else -1)
trainer = Trainer(model=tuned, args=args, train_dataset=train, data_collator=collate)
started = time.time()
trainer.train()
train_seconds = time.time() - started
print(f"trained in {train_seconds / 60:.1f} min")

# %%
model.gradient_checkpointing_disable()
model.config.use_cache = True
predictions += answer_all(tuned, tests, "tuned")
tuned.save_pretrained(OUT / "adapter")

with (OUT / "predictions.jsonl").open("w", encoding="utf-8") as out:
    for row in predictions:
        out.write(json.dumps(row) + "\n")
info = dict(smoke=SMOKE, model=MODEL, lora=LORA, train=TRAIN, counts=dict(train=len(train), seen=len(seen),
            held_out=len(held), real_charts=len(real)), train_minutes=round(train_seconds / 60, 1),
            gpu=torch.cuda.get_device_name(0) if DEVICE == "cuda" else "cpu",
            log=[entry for entry in trainer.state.log_history if "loss" in entry])
(OUT / "run_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
print("wrote", OUT / "predictions.jsonl", "and", OUT / "run_info.json")

# %%
# A quick look only: exact matches. The real grade comes from `python -m backend.teach --grade`.
from collections import defaultdict

answers = {i["id"]: i.get("answer") for i in seen + held}
tally = defaultdict(lambda: [0, 0])
for row in predictions:
    if row["split"] == "real-charts":
        continue
    key = (row["split"], row["model"])
    tally[key][0] += row["reply"].strip().strip(".").casefold() == str(answers[row["id"]]).casefold()
    tally[key][1] += 1
for (split, label), (right, total) in sorted(tally.items()):
    print(f"{split:9} {label:6} {right}/{total} exact")
