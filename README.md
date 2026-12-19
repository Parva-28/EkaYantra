# EkaYantra — Visual Task Factory

EkaYantra is a visual reasoning task factory and evaluation workspace built for the **Innodata AI Hackathon — Track 2 (Visual Task Factory)**.

**In one line:** a 0.5B vision model scores 12/16 on our network diagrams, exactly what answering Yes every time scores, and catches 0 of the 4 real outages. EkaYantra builds verified visual questions that expose that, and checks its own grader before trusting any score.

The primary study tests whether vision models can read network diagrams and distinguish an essential-link outage from a failure with a surviving backup route. Its frozen 16-diagram benchmark controls layout and link-state changes. NetworkX and a separately implemented BFS validate the answers independently of evaluated models. Additional synthetic families, human-reviewed images and custom charts are available through the generator. A [cross-family study](#cross-family-study-and-difficulty-sweep) runs 20 of the 25 image families (36 question types) through five vision models from 0.5B to about 1T parameters, and a difficulty sweep shows where each one starts to fail. An [Understanding study](#understanding-study) then asks whether a right answer survives when the same task is redrawn: 256 verified redraws of those tasks, a repeat-ask noise floor, and a text-only condition that separates misreading the image from failing to reason. [Teach a Model](#teach-a-model) trains a small model on 3,400 of the factory's verified tasks under rules fixed before training, and a [Trust Audit](#trust-audit) tests the grader that every score depends on. [Results at a glance](#results-at-a-glance) summarises them all.

## Start here

- **Live demo:** https://ekayantra.onrender.com. Every saved study, run, proof and image opens in the browser. It runs on Render's free plan, built from `deploy/Dockerfile`, with free-tier keys for Nemotron 3.5 Super VL (OpenRouter), Mistral Large 4 (NVIDIA Build) and FLUX scenes (Cloudflare). The first visit after 15 idle minutes can take up to a minute while it wakes. **The saved runs are the evidence.** A new live run on this small free server can stop part-way if the server restarts, and anything generated there is cleared when it does.
- **Read without installing:** download `EkaYantra-submission.zip` from the [v1.0 release](https://github.com/Parva-28/EkaYantra/releases/tag/v1.0), extract it and open `READ-IN-2-MINUTES.html`. Its pages work offline in a browser with no API keys.
- **Run the app:** follow the [Quickstart](#quickstart) or `docker compose up --build`. The saved studies and sample sets for all 25 image families load on first start.
- **Check the claims:** every number worth quoting, with its 95% interval and answers to the hard questions, is in [the headline numbers](submission/HEADLINE-NUMBERS.md), generated from the saved results by `python -m backend.headline`. See also [Results at a glance](#results-at-a-glance), [the requirement audit](submission/REQUIREMENTS-AUDIT.md) and [the problem and solution note](submission/PROBLEM-AND-SOLUTION.md).

## Quickstart

Requires Python 3.12 and Node.js 22. Run every command in this README from the `ekayantra` folder, the one that holds `package.json` and `backend/`. One folder up, PowerShell reports that the module could not be loaded. Set up and start the backend:

```powershell
python -m venv backend/.venv
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
backend\.venv\Scripts\python.exe -m uvicorn backend.main:create_app --factory --port 8000
```

In a second terminal run `npm install` then `npm run dev`, and open http://localhost:3000. On first start an empty `backend/data` is filled from `backend/seed`, so every saved study, model reply and proof is available without API keys. Run the tests with `backend\.venv\Scripts\python.exe -m pytest` (macOS/Linux: `backend/.venv/bin/python`). With Docker: `docker compose up --build`.

No credentials are needed to review saved results. To run new evaluations, copy `.env.example` to `backend/.env.local` and fill in the provider keys you have (see [provider settings](#private-provider-settings-for-local-development-and-docker)).

## Project report and reviewer guide

**Status on 5 December 2026.** The core Track 2 workflow is implemented. A user can generate a fresh visual question, inspect its independently derived answer, evaluate a configured vision model and reopen the saved evidence. The primary submission studies network reachability. The other families demonstrate how the factory extends to additional domains.

**Problem.** A red cross on a network diagram means one connection failed. An operator still needs to know whether the service is reachable. A false Yes can conceal an outage. A false No can trigger unnecessary escalation. EkaYantra tests the visual skill of tracing active links. The benchmark uses simplified diagrams and makes no operational prediction about a production network.

**Read by role.** For a live presentation use [the three-minute demo](#three-minute-demo). For a handover use [the website control guide](#website-control-guide), [technical vocabulary](#technical-vocabulary) and [the model inventory](#model-inventory). For development use [local setup](#local-development), [Docker](#running-with-docker-compose) and the family and provider sections below. For an offline review use [submission evidence](#submission-evidence-and-offline-review).

### Three-minute demo

The submission video follows these steps, and they work the same on any running copy. Everything shown is saved data, so no API key or model request is needed.

1. **The question (30 s).** Open **Workspace**. Ask, “If this link fails, can Computer A still reach Server B?” Step through the four variant buttons: original and rearranged share every link (Yes, Yes); the essential failure cuts B off (No); the backup failure leaves a route (Yes). Press **Reveal proof** to show the surviving path. Code drew the image and computed the key; NetworkX and a separate BFS agree, and a third checker reads the same answer back from the pixels alone.
2. **One factory, many images (30 s).** Press **Change image family** until a seismogram appears (it asks which time window has the largest motion; it usually takes a few presses). Press **Gain halved**: every swing is half as tall and the answer stays the same. Press **Shifted 10 s**: the same recording drawn later, so the answer moves to another window and the key moves with it. Every redraw passes both verifiers again. Press **Original** to return.
3. **A right answer is not understanding (60 s).** Open **Method** and scroll to *Does a right answer mean the model understood the image?* Point at the paired bars: SmolVLM is right on 35% of originals but understands only 13%, and when one fact changed it gave the old answer back 24 times out of 36. Mistral Large 4 kept all 28 tasks it finished and all 64 of their redraws. Show the noise floor (Nemotron 120B changes a quarter of its answers on the identical image, so part of its drop is variation) and open the heatmap of which redraws break which models.
4. **Judge’s Challenge (30 s).** From Workspace choose **Try the judge’s challenge**, pick a family chip, answer, then **Reveal proof** to see the verified key and how the saved models answered.
5. **Close (30 s).** On the primary network study, SmolVLM scores 12/16 yet catches 0 of 4 real outages, because answering Yes always scores 75% there. Every answer is checked three ways, 288 tests pass, the whole project cost $0, and every score links back to its image, raw reply and proof.

On the primary network study, the hosted comparison on identical inputs:

| Current hosted study | Both graded / eligible | Groq Qwen correct | OpenRouter Nemotron correct |
|---|---:|---:|---:|
| All diagrams | 14/16 | 14/14 | 7/14 |
| All failed links | 8/8 | 8/8 | 3/8 |
| Essential failure | 4/4 | 4/4 | 1/4 |
| Backup survives | 4/4 | 4/4 | 2/4 |

Both models attempted 16. One Qwen request had an interrupted outcome and one Nemotron reply was unscorable on a different diagram. Each model therefore graded 15 individually. The table restricts both to their shared gradable inputs. Earlier protocols, local runs, the ten-task pilot and simulated baselines have separate results.

### Results at a glance

Everything below is saved in the repository and reproducible offline. Open **Method** for the live tables, or `submission/READ-IN-2-MINUTES.html` in the release for a two-minute summary.

**Network reachability, the primary study** (16 frozen diagrams and a 16-diagram holdout of different topologies, one-word Yes/No prompt, identical inputs for every model). Always answering Yes scores 12/16 overall and 4/8 on the failed-link diagrams. SmolVLM's 12/16 runs on both sets are graded exactly like that rule.

| Model | Frozen 16 | Unseen holdout 16 | Failed-link diagrams (8) |
|---|---:|---:|---:|
| Mistral Large 4 (about 1T, NVIDIA Build) | 16/16 | 16/16 | 8/8 |
| Qwen 3.8 (27B, Groq) | 15/15 graded, 1 request interrupted | not run | 8/8 |
| Nemotron 3.5 Super VL (120B, OpenRouter free route) | 7/15 graded, 1 unscorable | not run | 3/8 |
| Qwen3-VL (2B, local) | 13/16 | 12/16 | 5/8 |
| SmolVLM (0.5B, local) | 12/16 | 12/16 | 4/8 |

**Cross-family study** (20 of the 25 families, 36 question types, 4 frozen medium-difficulty tasks each, 144 tasks). Always giving the most common answer in each cell would score 70/144 (49%).

| Model | Correct / graded | Correct / all 144 attempted | Unscorable |
|---|---:|---:|---:|
| Mistral Large 4 (about 1T) | 137/138 (99%) | 137/144 (95%) | 6 |
| Nemotron 3.5 Super VL (120B, NVIDIA Build, thinking off) | 86/113 (76%) | 86/144 (60%) | 31 |
| Nemotron 3 Nano Omni (30B, 3B active) | 100/144 (69%) | 100/144 (69%) | 0 |
| Qwen3-VL (2B, local) | 69/124 (56%) | 69/144 (48%) | 20 |
| SmolVLM (0.5B, local) | 50/136 (37%) | 50/144 (35%) | 8 |

**Difficulty sweep** (six question types at easy, medium and hard, 4 tasks per cell, 72 tasks, baseline 33/72). Correct / graded:

| Model | Easy | Medium | Hard |
|---|---:|---:|---:|
| Mistral Large 4 | 24/24 | 24/24 | 23/23 |
| Nemotron 3.5 Super VL (120B) | 19/22 | 16/22 | 15/22 |
| Nemotron 3 Nano Omni (30B) | 19/24 | 19/24 | 12/24 |
| Qwen3-VL (2B) | 14/24 | 16/24 | 13/24 |
| SmolVLM (0.5B) | 11/24 | 10/24 | 16/24 |

**Understanding study** (the cross-family originals plus 256 verified redraws: 170 keep every fact, 86 change one visible fact and therefore the answer). A task counts as understood only when the model answers the original and every redraw of it correctly. The noise floor is how often the model changes its answer when the identical image is asked again. Hosted models ran a capped subset of six families (networks, bar and pie charts, financial charts, tables, grids and lab reports) to stay within free limits.

<!-- understanding:start -->
| Model | Tasks scored | Accuracy | Understanding | Kept answer | Followed the change | Repeated old answer | Noise floor |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mistral Large 4 (about 1T) | 28 | 28/28 (100%) | 28/28 (100%) | 44/44 (100%) | 20/20 (100%) | 0/20 (0%) | n/a |
| Nemotron 3.5 Super VL (120B) | 76 | 47/76 (62%) | 33/76 (43%) | 57/68 (84%) | 28/34 (82%) | 2/34 (6%) | 14/57 (25%) |
| Nemotron 3 Nano Omni (30B) | 76 | 51/76 (67%) | 43/76 (57%) | 73/80 (91%) | 34/37 (92%) | 3/37 (8%) | 14/76 (18%) |
| Qwen3-VL (2B, local) | 144 | 69/144 (48%) | 48/144 (33%) | 70/82 (85%) | 40/54 (74%) | 13/54 (24%) | 4/122 (3%) |
| SmolVLM (0.5B, local) | 144 | 50/144 (35%) | 18/144 (13%) | 48/60 (80%) | 10/36 (28%) | 24/36 (67%) | 0/136 (0%) |

Seeing or reasoning (same question as text, no image):

| Model | Right both ways | Misread the image | Right only with the image | Wrong both ways |
|---|---:|---:|---:|---:|
| Nemotron 3.5 Super VL (120B) | 39 | 9 | 8 | 5 |
| Nemotron 3 Nano Omni (30B) | 41 | 5 | 10 | 20 |
| Qwen3-VL (2B, local) | 25 | 7 | 18 | 31 |
| SmolVLM (0.5B, local) | 13 | 8 | 20 | 53 |
<!-- understanding:end -->

What the Understanding study shows:

- **A right answer often does not survive a redraw.** Every model with a full run loses ground once the redraws must also be right: SmolVLM falls from 35% to 13%, Qwen3-VL from 48% to 33%, Nemotron 120B from 62% to 43% and Nano 30B from 67% to 57%. Mistral Large 4 kept 28 of 28 tasks and all 64 of their redraws, including every redraw that changed the answer.
- **Small models answer from habit when a fact changes.** After a correct original, SmolVLM repeated its old answer on 24 of 36 fact-changing redraws and Qwen3-VL on 13 of 54. The Nemotron models did so on 2 of 34 and 3 of 37.
- **The noise floor decides what counts.** Asked the identical image again, Nemotron 120B changed 25% of its gradable answers and Nano 18%, so a good part of their redraw drop is ordinary variation. The local models almost never changed (Qwen3-VL 4 of 122, SmolVLM 0 of 136), so their drops come from the redraws themselves.
- **Seeing or reasoning depends on the family.** On network diagrams Nemotron 120B answered 7 tasks correctly from the written link list but wrongly from the picture, a reading failure. Nano got 13 of 20 network tasks wrong both ways, a reasoning failure. The small models were often right only with the image, so the text form is no shortcut for them.
- **Coverage.** Mistral's run was stopped at 16:00 IST on 6 December when NVIDIA Build slowed to minutes per reply, so it has redraw results for 28 tasks and no repeat-ask or text-only results. Hosted models covered six families. Four originals per question type make these screening results, like the other studies.

**Teach a Model** (SmolVLM 0.5B fine-tuned with LoRA for 95 minutes on a free Kaggle T4, on 3,400 verified tasks from 19 families; the test split and the success rule were fixed before training). Correct answers, base model and after training:

| Test set | Base | Trained | Change | McNemar p |
|---|---:|---:|---:|---:|
| New pictures from the 19 trained families (401) | 145 (36%) | 253 (63%) | +26.9 pts | < 0.001 |
| 6 families never trained on (180) | 56 (31%) | 44 (24%) | −6.7 pts | 0.088 |
| ChartQA real charts (250) | 93 (37%) | 85 (34%) | −3.2 pts | 0.13 |

By the pre-registered rule there is no measured transfer to unseen families, and the ChartQA drop counts as harm (more than 2 points). The verified tasks teach the families they cover; they did not teach general picture reading. On 5 of the 6 unseen families both models gave one fixed reply to at least 70% of the questions.

**Trust Audit.** None of 756 tricky replies (hedges, two answers, self-corrections) is graded correct, 3,215 of 3,216 saved grades reproduce, and the question words alone score 125/401, the same as always giving the most common answer. SmolVLM's network replies are graded exactly like always answering Yes: 12/16, but 0 of the 4 essential-link outages. A person labelling 100 saved replies blind agreed with the grader on 83 of 100 (Cohen's kappa 0.73, one rater), and the grader never gave credit the person withheld.

**What these results support, and what they do not.**

- Accuracy follows model size in the cross-family study, from 99% at about 1T parameters to 37% at 0.5B. The 0.5B model scored below the always-most-common-answer line, and the 2B model was level with it, so neither is reading these images reliably.
- Tracing connections was the hardest skill. Pooled over all five models it scored 48%, against 62% for spatial reasoning, 75% for map reading, 76% for charts and 82% for tables and documents. Mistral traced 29/29 while the other four models scored between 25% and 50%.
- Format discipline is a separate weakness. Nemotron 120B left 22% of its replies unscorable, usually reasoning with the answer buried at the end, so its 76% graded accuracy falls to 60% when every attempt counts. Nano 30B never had that problem and scores higher on the all-attempted measure.
- Difficulty hurt the middle of the size range: Nano fell from 79% to 50% and Nemotron 120B from 86% to 68% between easy and hard, while Mistral stayed at 100%. The two small models sit near chance at every level, so the sweep says nothing about a trend for them. The small SmolVLM rise at hard is noise.
- Four tasks per cell, one answer-format instruction per question type and one protocol per model make these screening results. They show where to look. They are not rankings. The skill groups are my own assignment of families to skills.
- Qwen 3.8 (27B) appears only in the network study: Groq's free plan allows 200,000 tokens a day (about 95 image requests), which cannot cover the 216 tasks of the two broader studies.
- The organizers do not publish which models count as frontier. Mistral Large 4 is the largest model tested and an open-weight model of about 1T parameters. Eligibility is still unconfirmed.

Three corrections made during these studies are part of the record rather than hidden: a comparison-question answer-format mismatch (references said "Series Alpha" while the instruction asked for "Alpha"), a symmetric rule that a label question needs a bare label (a sentence or paragraph is unscorable for every model), and an ambiguous object-scene prompt (several objects share a colour, so the instruction now asks for colour and shape and replies from the old prompt were retired and re-requested). Each is covered by tests, and rescoring notes are saved on every changed run.

### How this relates to VQA and ChartQA

Two public benchmarks frame this work. EkaYantra uses none of their images, questions or code.

| | [VQA](https://visualqa.org/) | [ChartQA](https://aclanthology.org/2022.findings-acl.177/) | EkaYantra |
|---|---|---|---|
| Images | Photos and abstract scenes | Bar, line and pie charts collected from the web | Generated from structured data |
| Reference answers | Ten human answers per question | Human-written and machine-generated | Computed by code; networks are checked by two methods |
| Grading | [Credit by agreement with human answers](https://visualqa.org/evaluation.html) | Numbers within 5%, text exact | Exact match after light normalisation; unscorable replies counted separately |
| Guard against shortcuts | VQA v2 pairs one question with two images that have different answers | Not its focus | Essential-failure and backup-route pairs, repeated-answer baselines, hidden-image test |

**Paired score.** In each controlled set, one failed link disconnects Server B (No) and another leaves a backup route (Yes). The paired score counts a set only when both are answered correctly, the same principle as VQA v2's complementary pairs. A model that repeats one answer gets half of those diagrams right and passes no pair. On the unseen holdout SmolVLM answered 4/8 failed-link diagrams correctly and passed 0/4 pairs. On the frozen hosted set, the current-protocol Nemotron run answered 3/8 and passed 0/4; an earlier run with different request settings could score only two sets and passed both. Mistral Large 4 and Qwen 3.8 passed 4/4. Four sets are a small sample.

**Why the grading stays strict.** Our references are exact values, so a tolerance would accept wrong answers. We checked the saved replies: of 125 wrong numeric replies, ChartQA's 5% tolerance would accept none, and of 127 unscorable replies, a simplified VQA-style cleanup (articles, number words zero to ten, commas, percent signs) would grade none as correct. That cleanup is our approximation, not the official VQA evaluator. Reproduce both counts with `python -m backend.metric_check`.

**What we do not cover yet.** Chart questions that refer to marks by colour or position, multi-step chart calculations, and unanswerable questions such as those in [ChartQAPro](https://arxiv.org/abs/2504.05506). We have not evaluated any model on VQA or ChartQA data.

### Controlled Network Benchmark: what a judge can check

Featured benchmark: `50f397ee07034b9b922d8d6743ef76b2` (seed `controlled-demo-v1`, 4 sets × 4 variants = 16 diagrams). The same workflow applies to the local primary run of the same frozen set (`51e7ef3b…`) and to the holdout (`77fdea2b…`, seed `controlled-holdout-v1`).

1. **The practical problem.** Can a vision model tell an outage from a failed link that still has a working backup route? A false Yes hides an outage; a false No triggers an unnecessary escalation.
2. **Generation.** The frozen configuration is family `network-diagrams`, mode `controlled-network-benchmark`, difficulty `medium`, 4 sets, plus the seed. `comparison.generate_controlled_benchmark` builds each set from a per-set seed (`controlled-network-benchmark-v1:<seed>:<n>`). Original: every link active. Rearranged: the same nodes and links in new positions. Essential-link failure: one link on the route fails and the server becomes unreachable. Failed link with surviving backup: a different single link on the route fails but another route remains. Both failures keep the original positions. The ordered questions and SHA-256 of every clean PNG are frozen in the experiment's `inputFingerprint` and in `benchmarks/controlled-network-benchmark-v1.json`.
3. **Task validity.** The clean PNG shows every device label, every link and its state (solid active, dashed with a cross failed) and a legend. The question names only the two endpoints. NetworkX computes reachability and a route; a separately written breadth-first search walks the active links. A task is saved as verified only if both agree. The task page shows both outputs in device names, and the offline verifier recomputes both from the saved graph.
4. **Repeatability.** The workspace opens with the pipeline Generate → Reproduce → Verify → Evaluate, each step showing saved evidence, with **Reproduce now** on step 2. The benchmark page shows a saved and a freshly regenerated PNG side by side with full SHA-256 hashes, and a history of repeated runs with the same regenerated input fingerprint. On the benchmark page select **Verify reproducibility**, or run `python -m backend.reproducibility 50f397ee07034b9b922d8d6743ef76b2`. It regenerates the benchmark from the saved settings in scratch storage, matches tasks by set and variant, hashes the regenerated PNG bytes, re-hashes the saved PNGs, and compares question, assumptions, reference answer, set seed, failed link and graph hash. Observed on 5 December 2026: **clean images 16 of 16 matched, task records 16 of 16 matched**, saved PNGs 16 of 16, proof images 16 of 16, checked-in manifest matched. The same result held for the primary run and the holdout. Environment: Python 3.12.15, Pillow 11.2.1, NetworkX 3.4.2, Windows 11. The check reports pixels and file bytes separately. On the same Windows environment both are 16 of 16. In the Linux Docker container (Python 3.12.16, Pillow 11.2.1) the pixels and task records are 16 of 16 but the PNG bytes are 0 of 16, because the PNG compression differs; the result is verified and labelled that way. A single changed pixel is reported as "Image changed". In a test on a disposable copy with one saved PNG altered, the page reported "Reproducibility mismatch · Set 3 · Essential link failure: Saved PNG altered", while the regenerated images still matched 16 of 16. The original data was not touched.
5. **Model evaluation.** Each model received only the clean PNG and the question followed by "Answer with one word, Yes or No." The proof image, graph data and reference answer are not sent (`backend/tests/test_reproducibility.py` checks this). Replies are graded locally against the verified reference, and a leading Yes or No is accepted. Graded replies on the 16 diagrams: Mistral Large 4 16 of 16 (16 correct). Qwen 3.8 27B 15 of 16 (15 correct, 1 request interrupted). Nemotron 3.5 Super VL current protocol 15 of 16 (7 correct, 1 unscorable). Nemotron earlier protocol 14 of 16 (13 correct). Representative mistake: in Set 1's surviving-backup diagram the current Nemotron run answered No while Mistral and Qwen answered Yes. Open the benchmark, then **Inspect full evidence** on that card, or read `task.html` in the offline evidence package.
6. **Manual changes.** None to the network benchmark: all 16 frozen images regenerate from the seed with identical pixels, and all 16 task records match. The rescoring notes recorded on 5 December apply to the cross-family study and the difficulty sweep, not to these 16 diagrams, whose grading (`answer-v1`) is unchanged.
7. **Judge review.** Select **Download offline evidence** on the benchmark page, or use the one inside the release ZIP. Extract it and open `review.html`, then **Follow one task end to end**. `manifest.json`, `verification.json` and `reproducibility.json` sit beside it. Run `python -m backend.judge_package PATH` on the ZIP or the extracted folder. A successful run prints `Verified 16 clean images and 16 proof images.` then `Manifest, solver evidence and reproducibility report agree with results.json.` and the per-model grades. Changing any packaged image makes it fail with `Clean image SHA-256 mismatch`. To reproduce locally, follow the Quickstart and open `/experiments/50f397ee07034b9b922d8d6743ef76b2`.

### Website control guide

Braces in paths denote saved record IDs. Multiple buttons that perform the same action share an entry. In-page controls keep the current URL unless a destination is given.

| Screen or control | What happens when you use it |
|---|---|
| Header on all pages | **EkaYantra / Workspace** opens `/`. **Create experiment** opens `/experiments/new`. **Task library**, **Method** and **Models** open `/tasks`, `/method` and `/models`. **Skip to content** focuses the main area. **Dark mode / Light mode** changes the browser theme and remembers it on this device. |
| Workspace tour | Opens by itself on a first visit and highlights five controls. **Next / Back** move the spotlight. **Finish**, **Skip tour** or Escape closes it. The **Workspace tour** button under the network diagram replays it. |
| Workspace benchmark | **Open benchmark** opens `/experiments/{id}` for the matching frozen study. **See model results** jumps to its `#scores`. **Read the method** opens `/method` when the saved benchmark is unavailable. The four variant buttons replace the diagram. **Reveal proof / Show clean input** toggles the reviewer overlay. **Change image family** swaps the network for a verified task from another family (chart, table, scene, lab report, seismogram and so on). Its redraw buttons (for example **Axes swapped**, **Transposed**, **Facing right**, **OHLC bars**, **In feet**, **Flood moved**) redraw that image from its saved task data. Each redraw is checked again by both verifiers, and its answer key comes from the change itself. **Original** restores the graded image, and **Another task** picks a different task from the same family. On the workspace redraws are for inspection; the Understanding study saved the same redraws as tasks and graded models on them. |
| Workspace discovery | **Try the judge’s challenge** opens the study’s investigation page in challenge mode. A family tile opens the library filtered to that family. **View all families** opens the library. **Read the method and evidence** opens Method. |
| Recent experiments | Filter by family to narrow the list. A card opens its experiment. **Show more experiments** reveals more rows. **Retry** reloads failed data. Warning dismissal hides a notice. Local preview removal/reset acts on browser preview storage. Server experiment deletion has a separate confirmation on its detail page. |
| Create experiment | Open the family picker, search, select a tile, or **Clear search**. Selection updates available modes and questions. **Generate sample data** opens synthetic settings. Set name, question type, difficulty, count or comparison set count, seed and optional notes as available. **New seed** changes the seed field. **Preview first task** renders a preview. **Generate tasks** saves the batch and opens its detail page. **Cancel** returns home. |
| Financial charts → Use my data | Edit title, unit, period and amount. **Add row / ×** edits the table. **Load sample** restores sample values. **Paste spreadsheet rows → Apply rows** fills the editor. For Excel, choose a workbook, sheet and two different columns, then **Apply columns to table**. Select the question, **Preview chart**, inspect clean/proof views, then **Save task** to open the saved experiment. Changing inputs requires a current preview before saving. |
| Object scenes → Describe a scene | **Generate scene** sends one deliberate FLUX request and opens the saved scene needing review. The dedicated generator also exists at `/experiments/new/scene`. **Clean input / Verification proof** displays the saved picture. Mark or adjust the oval by dragging or **Enter oval bounds with the keyboard → Apply oval**. Enter the question, subject and answer, confirm the visible evidence, then save the review. Regeneration consumes a new image request. Editing a review on a copy preserves prior history and requires fresh confirmation. |
| Upload images | Choose files or a folder, assign the family where offered, name the experiment, enter each image’s question and reference, and confirm each answer. **Save reviewed experiment** opens the saved set once all items are reviewed. Uploaded answers have human provenance. |
| Task library | Search or filter by family, question type, difficulty and verification status. **Reset filters** clears an empty search. Select a thumbnail to update the inspector. **Reveal / Hide reference answer** toggles the key and proof. **Open saved experiment** follows the selected task’s parent. **Retry** reloads backend tasks. Fixture examples carry their own label. |
| Experiment detail | Select a task to update its image, question, answer panel and model-response context. **Reference answer** expands/collapses the key and explanation. **Enlarge** opens an image dialog. **Actual size / Fit image** changes zoom. **Close** or Escape returns to the same task. Missing records offer navigation back to the workspace or generator. |
| Comparison detail | **Diagrams**, **Evaluation results**, **Run evaluation** jump to their sections. The set selector changes the related diagrams. **Reveal proof** switches to proof images. **Verification details** expands the solver evidence. Saved-run selectors change which model replies and scores appear together. |
| Evaluation panel | Select a model card. Disabled cards explain offline or missing setup. **Evaluation settings** offers OpenRouter output ceilings of 1,024, 4,096 or 8,192 tokens. Where supported, **Answer mode** selects model default or direct answer. Multi-task OpenRouter runs can stop when an output limit is reached without an answer. Check planned requests before **Run evaluation**. Starting a run creates a saved run and displays progress. **View running result** selects the active run. **Saved runs** changes history selection without making an inference request. **Reload runs / Retry setup check** refresh saved state or availability. |
| Run details & task review | Opens `/experiments/{id}/review/{runId}/{taskId}`. **Failure analysis** opens that route at an affected task. Task links change the selected response within the run. Inspect the exact clean input, raw reply, key, grade and available evidence. **Request settings** expands recorded parameters. **Reload evidence** retries a failed read. **Back to experiment** returns to the parent. |
| Experiment downloads and management | **Download offline evidence** exports a controlled study. **More actions → Download results JSON** includes grading evidence. **Download benchmark ZIP** contains clean evaluation inputs. **Delete** asks for confirmation before removing the experiment and its saved tasks/evaluations. **New experiment / Describe another scene** opens the relevant generator. |
| Investigate model behavior | Opens `/experiments/{id}/investigate`. **Blind vs. Sighted** compares hidden and visible inputs. **Show Me the Route** checks the verdict and each reported hop. Choose model and applicable scope. **Review request plan** previews reused inputs and new requests. **Run … requests** executes the plan. **Saved investigations** opens history. **Resume unattempted requests** continues eligible partial work. Select a response to inspect it and **Reveal proof** to check it. **Back to benchmark** returns to the experiment. |
| Judge’s Challenge | Family chips across the top choose what to play: **Network pairs** or any saved image family. **⤮ Random family** jumps to a different one. For network pairs, choose Network A or B. For other families, pick from the answer buttons (Yes/No, Below/Within/Above, Higher/Lower, letters and similar) or type a number. **Reveal proof** shows the verified answer, the proof image and the saved model replies for that task. **Try another pair / Try another image** changes the case. **Enlarge / Close** inspects an image. Playing the challenge only reads saved evidence and makes no model requests. |
| Method | **Inspect the benchmark**, study titles and example links open saved records. The Understanding section shows accuracy against the Understanding Score per model, the noise floor, the seeing-or-reasoning table and **Which redraws break which models**, a heatmap that can be collapsed. Expand the excluded-case explanation and follow a model-specific link to its exact task review. **Download hosted evidence / Download offline evidence** retrieves the relevant study package. **Reload** retries the evidence read. *Can the grader be trusted?* shows the Trust Audit: tricky replies accepted, saved grades reproduced, the words-only score, a person's agreement with the grader and every network run next to the always-Yes and always-No rules. |
| Teach a Model | Shows the pre-registered result: the verdict, base and trained bars with 95% Wilson intervals and the guessing floor, each held-out family with its most common reply before and after training, the tasks training changed (expand to see the images), the loss curve, the frozen rule and the dataset card. |
| Models | **Refresh status** reloads backend configuration and recorded checks. Select a verified saved set and choose **Open evaluation and saved runs** to open its experiment. If no eligible set exists, the creation link opens the generator. Refreshing status does not grade an image. |
| Offline judge review | Extract the release and open `review.html`. Follow the two-reply example, reveal the proof, inspect exclusions and open the holdout. |

### Model inventory

Snapshot from the running backend’s `/api/models` and `/api/evaluation/options` on 4 December, with the 5 December study runs added. A saved successful check is historical. Availability and quotas can change. Reading these endpoints made no inference requests.

| Provider / runtime | Exact model or role | Operational evidence |
|---|---|---|
| OpenRouter | `nvidia/nemotron-3.5-super-vl:free` | Selectable. Last recorded check succeeded. Current matched hosted run has 7 correct on the 14 shared gradable diagrams. |
| NVIDIA Build | `mistralai/mistral-large-4-1t-a52b` | About 1T parameters (52B active). Saved real runs: 16/16 on the frozen network benchmark, 16/16 on the holdout, and the cross-family and difficulty studies. Trial credits, no retries. |
| NVIDIA Build | `nvidia/nemotron-3.5-super-vl-120b-a12b`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | Run only through `backend.cross_family`, thinking switched off. They are not offered in the evaluation picker, which lists the configured Mistral model. |
| Groq | `qwen/qwen3.8-27b` | Dedicated hosted benchmark runner. Saved real study. Inspect it through Method or saved results. Its hosted Qwen is different from the 2B local model. The free plan's 200,000 tokens a day limits it to about 95 image requests, so it is in the network study only. |
| Cloudflare Workers AI | `@cf/black-forest-labs/flux-1-schnell` | Text-to-image generator for custom scenes. Last recorded generation check succeeded. Visual answer grading uses a separate evaluator. |
| Local llama.cpp | `local/Qwen3VL-2B-Instruct-Q4_K_M` and `local/SmolVLM-500M-Instruct-Q8_0` | Both weight files and vision projectors are installed in `.runtime/local-vision/`. Both servers reported offline during this review. The picker can display them disabled. Saved runs remain readable. |
| Historical pilot / mock providers | GPT-4o mini and Gemini 2.5 Flash-Lite on ten shared pilot tasks. Labeled mock providers exercise deterministic test behavior. | The pilot is separate real evidence with older provenance. Mock replies test the application and do not count as live accuracy. |

On the original PC the model directory is `ekayantra\.runtime\local-vision`. The launcher uses `bin/llama-server.exe` and a matching `mmproj-*.gguf` for each model. Start Qwen with `.\start-local-vision.ps1 -Model Qwen -Port 8340` and SmolVLM in a second terminal with `.\start-local-vision.ps1 -Model SmolVLM -Port 8341`. Check the backend local-vision settings below and refresh the picker. The submission excludes runtime binaries, model weights and credentials. Reviewing past runs needs none of them.

### Tools, reused components and AI assistance

Declared so a reviewer knows exactly what was written here and what was reused.

| What | Used for | Notes |
|---|---|---|
| NetworkX 3.4 | Primary network solver (reachability, critical links, shortest route, minimum cut) | The second solver is our own BFS/Dijkstra in `backend/families/networks.py`; it does not import NetworkX. |
| Pillow 11.2 | Drawing every PNG, the pixel-only network reader and the reproducibility pixel comparison | All drawing and reading code is ours. |
| FastAPI, Uvicorn, SQLite, httpx, openpyxl | Backend API, storage, provider calls, spreadsheet export | Standard libraries, pinned in `backend/requirements.txt`. |
| Next.js 16, React 19, Tailwind CSS 4, Geist font | Workspace frontend | Pinned in `package.json`. |
| pytest | 288 automated tests plus the mutation check | See [Mutation testing](#mutation-testing). |
| llama.cpp with SmolVLM 500M and Qwen3-VL 2B | Local models under evaluation | Run as an external server; weights are not in the repository. |
| OpenRouter, NVIDIA Build, Groq | Hosted models under evaluation | Listed in the [Model inventory](#model-inventory). Models are only evaluated; none of them produces a reference answer. |
| Cloudflare Workers AI (FLUX.1 schnell) | Drawing described scenes on request | A person confirms each scene's answer before any model sees it. |
| Claude Code (Anthropic) | AI coding assistant during development, documentation, the deck and the demo video | Every generator, verifier and grading rule is covered by the tests and the mutation check below; reference answers always come from the verifiers, never from an AI model. |
| edge-tts and FFmpeg | Narration and encoding of the demo video | Not part of the running application. |

No component from an existing visual benchmark (VQA, ChartQA or similar) is reused; tasks, images and answer keys are all produced by this repository's generators.

### Mutation testing

The guide recommends proving that the tests catch deliberately broken code. `backend/mutation_check.py` breaks one checker at a time, runs the full test suite against the broken code, and restores the file byte for byte. A mutant is killed when at least one test fails.

```powershell
backend\.venv\Scripts\python.exe -m backend.mutation_check
```

Result on 6 December 2026: **9 of 9 mutants killed.**

| Mutant | What was broken | Caught by |
|---|---|---|
| `primary-solver-flipped` | NetworkX answers reachability backwards | `test_comparison.py::test_seeded_network_comparison_has_both_types_at_each_difficulty` |
| `bfs-uses-failed-links` | The independent BFS treats failed links as usable | `test_comparison.py::test_seeded_network_comparison_has_both_types_at_each_difficulty` |
| `agreement-always-true` | The two network solvers always "agree" | `test_pipeline.py::test_checker_disagreement_rejects_whole_batch_and_saves_evidence` |
| `dijkstra-ignores-latency` | The independent route checker counts hops, not latency | `test_pipeline.py::test_all_families_generate_verify_render_and_isolate_overlays[network-diagrams-shortest-route]` |
| `pixel-reader-counts-down-links` | The pixel-only reader follows failed links | `test_comparison.py::test_comparison_normal_flow_reproducibility_rendering_and_exports` |
| `bar-pie-agreement-skipped` | Bar and pie charts skip the second checker | `test_pipeline.py::test_checker_disagreement_rejects_whole_batch_and_saves_evidence` |
| `grader-accepts-anything` | Any parsable reply is graded correct | `test_comparison.py::test_comparison_normal_flow_reproducibility_rendering_and_exports` |
| `yes-no-not-strict` | Yes/No questions accept any reply | `test_comparison.py::test_comparison_normal_flow_reproducibility_rendering_and_exports` |
| `reproducibility-always-same` | The reproducibility check calls different pictures identical | `test_reproducibility.py::test_a_single_changed_pixel_is_still_a_mismatch` |

The first run found a real gap: `bar-pie-agreement-skipped` survived, because no test fed the bar and pie verifier two disagreeing checkers. The checker-disagreement test now covers bar charts as well as networks, and the mutant is killed.

Results are written to `submission/mutation-results.json`. The runner stops with an error if a mutant no longer matches exactly one line of live code, so the catalogue cannot silently go out of date.

### Saved studies and run ledger

These are individual saved runs from the focused submission snapshot. A study can contain earlier attempts with different settings. The matched comparison above uses its two specified runs on identical inputs. Select the study in Method to inspect the exact run settings and failed or excluded cases.

| Study | Model | Correct / graded | Attempted / eligible | Unscorable | Request failed |
|---|---|---:|---:|---:|---:|
| [primary](http://127.0.0.1:8352/experiments/51e7ef3b6f794556bcbd29f3dd992375) | `local/SmolVLM-500M-Instruct-Q8_0` | 12/16 | 16/16 | 0 | 0 |
| [primary](http://127.0.0.1:8352/experiments/51e7ef3b6f794556bcbd29f3dd992375) | `local/Qwen3VL-2B-Instruct-Q4_K_M` | 13/16 | 16/16 | 0 | 0 |
| [primary](http://127.0.0.1:8352/experiments/51e7ef3b6f794556bcbd29f3dd992375) | `local/Qwen3VL-2B-Instruct-Q4_K_M` | 0/0 | 16/16 | 16 | 0 |
| [primary](http://127.0.0.1:8352/experiments/51e7ef3b6f794556bcbd29f3dd992375) | `local/SmolVLM-500M-Instruct-Q8_0` | 10/13 | 16/16 | 3 | 0 |
| [holdout](http://127.0.0.1:8352/experiments/77fdea2b348b42c9b31a7096d053da79) | `local/SmolVLM-500M-Instruct-Q8_0` | 12/16 | 16/16 | 0 | 0 |
| [holdout](http://127.0.0.1:8352/experiments/77fdea2b348b42c9b31a7096d053da79) | `local/Qwen3VL-2B-Instruct-Q4_K_M` | 12/16 | 16/16 | 0 | 0 |
| [hosted](http://127.0.0.1:8352/experiments/50f397ee07034b9b922d8d6743ef76b2) | `qwen/qwen3.8-27b` | 15/15 | 16/16 | 0 | 1 |
| [hosted](http://127.0.0.1:8352/experiments/50f397ee07034b9b922d8d6743ef76b2) | `nvidia/nemotron-3.5-super-vl:free` | 7/15 | 16/16 | 1 | 0 |
| [hosted](http://127.0.0.1:8352/experiments/50f397ee07034b9b922d8d6743ef76b2) | `nvidia/nemotron-3.5-super-vl:free` | 13/14 | 16/16 | 2 | 0 |
| [holdout](http://127.0.0.1:8352/experiments/77fdea2b348b42c9b31a7096d053da79) | `mistralai/mistral-large-4-1t-a52b` | 16/16 | 16/16 | 0 | 0 |
| [hosted](http://127.0.0.1:8352/experiments/50f397ee07034b9b922d8d6743ef76b2) | `mistralai/mistral-large-4-1t-a52b` | 16/16 | 16/16 | 0 | 0 |
| [pilot](http://127.0.0.1:8352/experiments/ed03e8677bd74beaa97d424e461fe8c8) | `google/gemini-2.5-flash-lite` | 6/10 | 10/10 | 0 | 0 |
| [pilot](http://127.0.0.1:8352/experiments/ed03e8677bd74beaa97d424e461fe8c8) | `openai/gpt-4o-mini` | 7/10 | 10/10 | 0 | 0 |

A 0/0 entry has no graded denominator. Localhost links above use the presentation server on this PC. For a fresh development instance use the same path on port 3000.

### Technical vocabulary

| Term | Meaning in this project |
|---|---|
| Frontend and API | Next.js 16 App Router, React 19 and TypeScript implement pages, forms and client state. CSS and Tailwind style them. Next.js forwards `/api/*` to Python. FastAPI defines endpoints, Pydantic validates input and Uvicorn serves HTTP. |
| Storage and rendering | SQLite holds experiments, task specifications, reviews and runs. Pillow draws or decodes PNGs. openpyxl reads Excel sheets. Decimal arithmetic preserves monetary precision. Browser storage retains preferences and local previews. Docker Compose can run the frontend and backend with a persistent data volume. |
| LLM, VLM and multimodal | A large language model processes tokens. A vision-language model can also process images. The evaluation asks a VLM to combine a clean diagram with a written question. FLUX generates images. NetworkX and BFS compute graph answers. These are distinct roles. |
| Local inference, GGUF and quantization | Inference runs fixed model weights to produce a response. GGUF packages weights for llama.cpp. Q4_K_M and Q8_0 denote quantization formats that reduce memory requirements. The vision projector connects the encoded image to the language model. Repeated evaluation does not train the weights. |
| Graph, BFS and reference key | Devices are nodes and their connections are edges with statuses. Breadth-first search visits reachable nodes along active links. For controlled reachability a separate NetworkX computation must agree. The reference key comes from these solvers before the evaluated model answers. |
| Seed, manifest, hash and holdout | A seed and generator configuration reproduce a task specification. A frozen manifest fixes the questions and SHA-256 fingerprints of the exact clean PNG bytes. A holdout uses different frozen topologies to check whether an observation repeats. A hash detects byte changes; checking visual meaning requires a separate inspection. |
| Grading and coverage | Raw response is what the provider returned. Normalization extracts a comparable answer. Accuracy is correct divided by correct plus incorrect. Unscorable, failed and missing are separate outcomes. Attempted and eligible counts give coverage. A paired comparison passes only when both original and variant are correct. |
| Token ceiling, latency and HTTP errors | The token ceiling bounds output length. Hitting it may leave no gradable answer. Latency measures elapsed request time. HTTP 400 indicates request rejection, 403 an access denial and 429 rate or quota pressure. Missing reported cost is unavailable. |
| Fixture, mock and human-verified | A fixture is an example task. A mock simulates a provider. A human-verified task records a reviewer’s confirmation from the actual picture. Proof overlays, source data and the reference answer stay out of standard model inputs. |

### Handover and next decisions

- **Demonstrated:** real hosted comparison, saved local inference, clean/proof separation, offline scoring and image hash verification. The AI visual audit matched all 16 clean diagrams and all 12 written Yes routes used active links. The reviewer knew the study design.
- **Previously checked:** the backend test suite, production build, TypeScript and lint pass (see the release notes for the final count). The new-user tour, workspace findings card and Method scorecards were exercised at desktop and phone widths. A fresh backend started on an empty folder loaded all 143 saved experiments and 1,426 images from `backend/seed`. The eight-check audit covers the network studies, the cross-family study, the difficulty sweep, the Understanding study's frozen redraws and a pixel-only read-back of every saved reachability and failover image.
- **Before submission:** confirm any portal-specific upload limits and accepted frontier models, and rehearse the full site on the presentation machine. Localhost links work only on the machine running the site.
- **After submission:** prioritize additional independently frozen topologies, report replicated subgroup results, and investigate grounded route explanations. Keep protocol changes versioned. A model’s wrong reply supports a hypothesis about its mistake, not a claim about its internal reasoning.

### Cross-family study and difficulty sweep

Both studies are frozen the same way as the network benchmark: a manifest in `benchmarks/` fixes every family, question type, seed and the SHA-256 of every clean PNG (`cross-family-v1.json`, `difficulty-sweep-v1.json`). Each model receives the clean image, the question, its assumptions and one answer-format line. Replies are graded locally against the independently computed reference. Request settings, raw replies, per-reply latency and any rescoring note are saved on each run.

```powershell
.\backend\.venv\Scripts\python.exe -m backend.cross_family --verify                  # regenerate all 144 tasks and compare PNG file hashes (passes on the original Windows system; Linux compresses PNGs differently)
.\backend\.venv\Scripts\python.exe -m backend.cross_family --plan                    # requests still needed per model, no inference
.\backend\.venv\Scripts\python.exe -m backend.cross_family --run MODEL               # evaluate one model, zero retries inside a set
.\backend\.venv\Scripts\python.exe -m backend.cross_family --report                  # write submission/CROSS-FAMILY-FINDINGS.md and the results JSON
.\backend\.venv\Scripts\python.exe -m backend.cross_family --study difficulty --verify   # the same for the difficulty sweep
.\backend\.venv\Scripts\python.exe -m backend.nvidia_benchmark --run                 # Mistral Large 4 on the frozen network benchmark and the holdout
```

Rules that apply to every model alike:

- **One request per task, no retries.** A set that times out is retried in a later pass, never inside the same run. Quota and access errors stop that model.
- **Label answers must be bare labels.** A sentence or paragraph is unscorable, whether or not it mentions the right label, so a verbose model is neither rewarded nor charged with a wrong answer. Unscorable replies are listed in every table and counted as not correct in the all-attempted column.
- **Answer formats are versioned.** When an instruction changes, replies from the older format are retired from the scorecard and the set is requested again. Object-scene occlusion and relative-position moved to revision 2 after every model answered with only a colour, which several objects can share.
- **Free tiers only.** NVIDIA Build trial credits, Groq's free plan and local llama.cpp. Reasoning is switched off where the endpoint supports it, so replies stay short.
- **Models compared on the same cells.** The Method page, the workspace card and the two-minute page rank only the models that finished the same question types, and drop the least-covered model if that keeps more of the comparison.

Limits worth knowing: four tasks per cell is small, the grouping of families into skills is mine, local models are quantised (Q4_K_M and Q8_0), and thinking-mode settings differ between endpoints, so the 120B Nemotron in the cross-family study (NVIDIA Build, thinking off) is not the same run as the one in the network study (OpenRouter free route).

### Understanding study

Accuracy says a model got an answer right. It does not say the model read the image: it may have guessed, leaned on the question, or matched a familiar layout. The Understanding study tests that directly, using only the factory's own verified tasks.

1. **Redraws as tasks.** Every cross-family original is redrawn by its own family renderer and saved as a task of its own, linked to the original (`backend/views.py`, `redraw_entries`). A redraw never edits pixels: it changes the saved data and renders it again. Some redraws keep every fact (bars on their side, a rearranged network, a transposed table, a mirrored car), so the answer must stay the same. Others change one visible fact (the largest bar swapped with another, one network link switched, one candlestick flipped, one grid tile removed, a lab value moved into another range), so the answer must change. Every redraw passes the layout check and both verifiers again, and its key comes from them, never from a model. 256 redraws across all 36 question types are frozen in `benchmarks/understanding-v1.json` with their PNG hashes.
2. **Repeat ask.** The original images are asked a second time with an identical request. How often the answer changes is the model's noise floor: a redraw gap smaller than that is not a finding.
3. **Text only.** For the nine families whose pictures print their data directly (networks, bar and pie charts, financial charts, tables, grids, flowcharts, object scenes, lab reports and river gauges), the same question is asked with the image's facts written out as text and no image (`backend/text_inputs.py`). No answer field is ever included. Right from text but wrong from the image is a *misread*: the reasoning was there and the reading was not.

Scores per model: **accuracy** on the originals; **understanding** (original and every redraw right); **kept answer** and **followed the change** on redraws whose original was right; **repeated the old answer** when a fact changed but the reply did not; the **noise floor**; and the see-or-reason split. Every rate carries a 95% Wilson interval. A heatmap on the Method page shows which redraws break which models.

```powershell
.\backend\.venv\Scripts\python.exe -m backend.understanding --generate     # save the redraws as tasks and write the manifest
.\backend\.venv\Scripts\python.exe -m backend.understanding --verify       # rebuild every redraw from its original: same data, answer and PNG hash
.\backend\.venv\Scripts\python.exe -m backend.understanding --plan         # requests still needed per model and part
.\backend\.venv\Scripts\python.exe -m backend.understanding --run MODEL [--part redraws repeat text] [--only FAMILY ...]
.\backend\.venv\Scripts\python.exe -m backend.understanding --report       # write submission/UNDERSTANDING-FINDINGS.md and understanding-results.json
```

The cross-family rules apply unchanged: one request per task, no retries inside a set, free tiers only, and a quota or access error stops that model. Only tasks whose original and every redraw received a gradable reply are scored. Limits: four originals per question type, so read the heatmap as a pattern rather than cell by cell; hosted models covered six families, and Mistral Large 4 only part of them (its run was stopped when NVIDIA Build slowed to minutes per reply); and the text form is one plain rendering of the data, so a model can still fail it for reasons unrelated to the image.

### Teach a Model

Can the factory's verified tasks teach a model, and does what it learns carry over to images it never trained on? SmolVLM-500M-Instruct was fine-tuned with LoRA (rank 16, one epoch) on 3,400 verified tasks from 19 families, on a free Kaggle T4 GPU. It was then tested on 401 new-seed tasks from the trained families, 180 tasks from 6 families it never saw, and 250 human-written ChartQA questions on real charts.

The split, its fingerprint and the success rule were written to `benchmarks/teach-v1.json` and committed before training. Success needs at least 5 points on the held-out families with an exact McNemar p below 0.05; a drop of more than 2 points on ChartQA counts as harm. Any test task sharing an image or its data with training was removed. The dataset card (`submission/TEACH-DATASET-CARD.md`) records the checks: both solvers agreed on 3,981 of 3,981 tasks, and no test task overlaps training.

Kaggle produced only the replies (`submission/teach-v1/predictions.jsonl`, with `run_info.json`). They are graded here by the project's own grader. On a fresh clone, grading reads the committed answer key, `submission/teach-v1/tasks.jsonl`: every task's question, answer and image hash, checked against the pre-registered fingerprint, so a key with even one changed answer is refused. Anyone can grade the replies again from a fresh clone in seconds:

```powershell
.\backend\.venv\Scripts\python.exe -m backend.teach --grade submission/teach-v1/predictions.jsonl   # writes teach-results.json and TEACH-A-MODEL-FINDINGS.md
```

The training images were exported once, as a Kaggle dataset, and are not in the repository. `--export` refuses to run while `benchmarks/teach-v1.json` exists, because task ids are random and a new export would be a different study. The notebook is `kaggle/teach_a_model.py`.

The results are in [Results at a glance](#results-at-a-glance), on the **Teach a Model** page and in `submission/TEACH-A-MODEL-FINDINGS.md`. The page also shows each held-out family's most common reply before and after training, the tasks the training changed and the loss curve. Limits: one model, one training run and about 30 tasks per held-out family. The electricity family scores zero for both models because every reply gave a clock time instead of the requested number.

### Trust Audit

Every score in this project comes from one grader, so the Trust Audit tests the grader itself:

1. **Tricky replies.** 84 generated tasks across all 41 question types, plus the network benchmark's own grading mode, are graded with clean right answers, with replies that commit to no single answer ("Yes, No", "A or B", "Maybe A, maybe B", "Yes. Actually, No.") and with right answers in the wrong format. None of the 756 tricky replies is graded correct, and all 336 clean answers are. The audit found one weakness, now fixed: the benchmark mode accepted a leading Yes even when the reply went on to say No. No saved grade changed.
2. **Saved grades.** Every saved reply is graded again: 3,215 of 3,216 reproduce. The one change is a described-scene test from before a grading rule was added, outside the published studies.
3. **Guessing from the words.** A word-count model trained on the Teach a Model training questions, with no image, scores exactly what always giving the most common answer scores (125/401).
4. **Rules that never look.** Every saved run is compared with always Yes and always No on the network benchmark, and with the best fixed answer per row in the cross-family study and the difficulty sweep.
5. **Human agreement.** One person labelled a blind sheet of 100 saved replies (`submission/trust-audit/labelling-sheet.csv`) without seeing the grader's verdicts; the labels are in `submission/trust-audit/labels-parva.csv`. They agreed with the grader on 83 of 100 (Cohen's kappa 0.73). The grader never gave credit the person withheld; 14 of the 17 disagreements are replies the grader marked unscorable because they were not a bare answer, and in 3 the person gave credit the grader did not. One rater, labelled once and not revised after the comparison.

```powershell
.\backend\.venv\Scripts\python.exe -m backend.trust_audit            # writes submission/trust-audit.json and TRUST-AUDIT.md
.\backend\.venv\Scripts\python.exe -m backend.trust_audit --kappa submission/trust-audit/labels-parva.csv
```

Start the backend once before the first audit: it fills `backend/data` from the seed, and the audit opens that store read-only. The words-only check needs the local Teach a Model export and is skipped without it. The results are on the **Method** page under *Can the grader be trusted?* and in `submission/TRUST-AUDIT.md`.

### Synthetic generator registry

The dispatch table in `backend/generation.py` maps 25 families to 41 family/question combinations. Custom monthly sales, described scenes and reviewed uploads have separate entry points. The saved 20-family model study predates the five technical families (house blueprints, vehicle blueprints, circuit schematics, mechanical CAD drawings and inventory reports), so they have no saved model scores. These five ask a model to read printed labels or numbers on a clean sheet. Easy, medium and hard narrow the numeric margins for house, CAD and inventory sheets, and do not change the structure of the vehicle or circuit tasks. They regenerate with identical pixels on Windows and in the Linux container (60 of 60 images checked); the PNG file bytes differ between the two.

| Family ID | Supported question IDs |
|---|---|
| `earthquakes` | `quake-window` |
| `lab-reports` | `lab-range` |
| `ecg-strips` | `ecg-count` |
| `chest-phantoms` | `phantom-region` |
| `cold-chain` | `cold-duration` |
| `air-stations` | `air-highest` |
| `flood-maps` | `flood-road` |
| `water-reports` | `water-limit` |
| `inspection` | `missing-part` |
| `electricity` | `first-overload` |
| `solar-thermal` | `hottest-panel` |
| `access-plans` | `access-route` |
| `river-gauges` | `water-threshold` |
| `house-blueprints` | `plan-width` |
| `vehicle-blueprints` | `vehicle-wheelbase` |
| `circuit-schematics` | `circuit-trace` |
| `cad-drawings` | `cad-hole` |
| `inventory-reports` | `inventory-shortage` |
| `network-diagrams` | `disconnecting-link`, `failover-route`, `minimum-cut`, `reachability`, `shortest-route` |
| `financial-charts` | `candlestick`, `comparison`, `threshold`, `trend` |
| `object-scenes` | `counting`, `occlusion`, `relative-position` |
| `bar-pie-charts` | `bar-comparison`, `bar-difference`, `pie-share` |
| `table-grids` | `cell-lookup`, `row-aggregate`, `schedule-free` |
| `flowcharts` | `branch-count`, `decision-trace` |
| `geometry-grids` | `grid-area`, `grid-path`, `grid-symmetry` |

### Backend HTTP inventory

Generated from the running FastAPI schema. GET reads data, POST submits a job or preview, PUT commits a review and DELETE removes a saved experiment. For request fields, bounds and response schemas open [interactive API documentation](http://127.0.0.1:8000/docs). The website proxies these paths through Next.js.

| Method | Path | Operation |
|---|---|---|
| GET | `/api/submission/evidence` | Submission Evidence |
| GET | `/api/studies/{cross-family, difficulty-sweep, understanding, teach or trust-audit}` | Saved study scorecard or report |
| GET | `/api/health` | Health |
| GET | `/api/evaluation/options` | Evaluation Options |
| GET | `/api/models` | Models |
| POST | `/api/scenes/generate` | Generate Scene |
| POST | `/api/experiments/{experiment_id}/scene-revision` | Revise Scene |
| PUT | `/api/experiments/{experiment_id}/scene-review` | Review Scene |
| GET | `/api/experiments/{experiment_id}/evaluations` | Evaluations |
| POST | `/api/experiments/{experiment_id}/evaluations` | Evaluate |
| GET | `/api/experiments/{experiment_id}/challenge` | Judges Challenge |
| GET | `/api/experiments/{experiment_id}/investigations` | Investigations |
| POST | `/api/experiments/{experiment_id}/investigations` | Investigation Start |
| POST | `/api/experiments/{experiment_id}/investigations/plan` | Investigation Plan |
| POST | `/api/experiments/{experiment_id}/investigations/{run_id}/resume` | Investigation Resume |
| GET | `/api/experiments/{experiment_id}/investigations/{run_id}/inputs/{index}` | Investigation Input |
| POST | `/api/charts/workbook` | Read Workbook |
| POST | `/api/images/import` | Upload Images |
| POST | `/api/charts/preview` | Preview Sales |
| POST | `/api/charts/save` | Save Sales |
| POST | `/api/experiments/preview` | Preview Generated |
| POST | `/api/experiments/generate` | Generate |
| GET | `/api/experiments` | Experiments |
| GET | `/api/experiments/{experiment_id}` | Experiment |
| DELETE | `/api/experiments/{experiment_id}` | Delete Experiment |
| GET | `/api/experiments/{experiment_id}/export` | Export Experiment |
| GET | `/api/experiments/{experiment_id}/judge-package` | Export Judge Package |
| GET | `/api/experiments/{experiment_id}/benchmark` | Export Benchmark |
| GET | `/api/tasks` | Tasks |
| GET | `/api/tasks/{task_id}/model-input` | Model Input |
| GET | `/api/tasks/{task_id}/image` | Image |
| GET | `/api/tasks/{task_id}/explanation` | Explanation |
| GET | `/api/tasks/{task_id}/views` | Task Views |


Run the saved evidence audit with:

    .\backend\.venv\Scripts\python.exe -m backend.submission_audit

The report is saved to submission/requirement-evidence.json. The screenshots' requirement for frontier models remains subject to confirmation of model eligibility, because the organizers publish no list. The saved hosted pilot uses GPT-4o mini and Gemini 2.5 Flash-Lite. The strongest evidence is Mistral Large 4 (an open-weight model of about 1T parameters), which scored 16/16 on the frozen network benchmark and 16/16 on its holdout. Closed models such as GPT-5-class or Gemini Pro were not run because their APIs need paid access.

## Supported Image Families & Question Types

1. **Network diagrams (`network-diagrams`):**
   - `reachability` — Can Computer A reach Server B using only active connections?
   - `failover-route` — After a highlighted connection fails, is another route still available?
   - `disconnecting-link` — Which single active connection failure isolates Server B from Computer A?
   - `shortest-route` — What is the unique minimum total latency (ms) route from Computer A to Server B?
   - `minimum-cut` — How many active directed links must fail to stop Computer A reaching Server B?
2. **Financial charts (`financial-charts`):**
   - `trend` — Did the metric finish higher or lower between start and end periods?
   - `threshold` — How many periods closed strictly above the dashed target line?
   - `comparison` — Which series (Alpha or Beta) reached a higher peak value?
   - `candlestick` — How many bullish (teal, close > open) OHLC sessions appear?
3. **Object scenes (`object-scenes`):**
   - `counting` — How many objects matching a target color and shape appear?
   - `occlusion` — Which overlapping object sits completely on top (unobstructed)?
   - `relative-position` — Which object is farthest left, right, top, or bottom with a clear spatial margin?
4. **Bar & pie charts (`bar-pie-charts`):**
   - `bar-comparison` — Which category has the tallest bar?
   - `bar-difference` — What is the difference between the highest and lowest bar values?
   - `pie-share` — Which category accounts for the largest share of the pie chart?
5. **Tables & schedules (`table-grids`):**
   - `cell-lookup` — What value appears at the intersection of a named row and column?
   - `row-aggregate` — Which row has the highest total sum across all numeric columns?
   - `schedule-free` — How many time slots are Open across all listed rooms simultaneously?
6. **Flowcharts & logic (`flowcharts`):**
   - `decision-trace` — Following Yes/No decision branches from Start, which outcome is reached?
   - `branch-count` — How many distinct directed paths lead from Start to Approved?
7. **Grids & geometry (`geometry-grids`):**
   - `grid-path` — Can you reach G from S using 4-directional steps through white open tiles?
   - `grid-area` — How many shaded blue unit squares make up the contiguous region?
   - `grid-symmetry` — Which color completes the left-right mirror symmetry at '?'?

Applied families (one question type each):

| # | Family (`id`) | Question | Reference checker |
|---|---|---|---|
| 8 | River water levels (`river-gauges`) | `water-threshold` — Has the gauge reached its station warning level? | Station readings and the rendered waterline |
| 9 | Earthquake seismograms (`earthquakes`) | `quake-window` — Which window (A, B or C) has the largest absolute amplitude? | Searches the stored samples for the peak amplitude |
| 10 | Laboratory reports (`lab-reports`) | `lab-range` — Is the potassium result Below, Within or Above its printed interval? | Decimal comparison with the inclusive interval |
| 11 | ECG rhythm strips (`ecg-strips`) | `ecg-count` — How many R peaks lie between the two markers? | Counts saved peak positions between the markers |
| 12 | Chest X-ray phantoms (`chest-phantoms`) | `phantom-region` — Which region contains the bright insert? | Locates the inserted disk by its image coordinates |
| 13 | Cold-chain logs (`cold-chain`) | `cold-duration` — Was it above 8 °C for at least 30 consecutive minutes? | Longest run over the threshold in the stored log |
| 14 | Air-quality maps (`air-stations`) | `air-highest` — Which station is in the highest category? | Station readings against category bands |
| 15 | Flood extent maps (`flood-maps`) | `flood-road` — Which road crosses the flood area? | Intersects each road with the saved flood polygon |
| 16 | Water-quality reports (`water-reports`) | `water-limit` — Which sample exceeds its printed limit? | Compares each value with its own limit |
| 17 | Assembly inspection (`inspection`) | `missing-part` — Which socket is missing its fastener? | Socket occupied in the reference and empty in the inspected assembly |
| 18 | Electricity demand (`electricity`) | `first-overload` — At which hour does demand first exceed capacity? | First hourly value above capacity |
| 19 | Solar thermal panels (`solar-thermal`) | `hottest-panel` — Which panel is hottest? | Saved peak reading for each panel |
| 20 | Accessible floor plans (`access-plans`) | `access-route` — Is there a step-free route with every door ≥ 90 cm? | Checks both routes for a step and for any door under 90 cm |

Each applied task is built toward a seeded target answer, then a separate observation solver recomputes the answer from the saved readings. The batch is rejected if they disagree.

Custom inputs add monthly sales charts (`highest-sales`, `lowest-sales`, `largest-increase`), FLUX-described scenes reviewed by a person, and uploaded images with human-confirmed answers.

## Key Engineering Properties

- **Independent answer verification:** Synthetic tasks use family-specific checks on their specifications (e.g., NetworkX vs pure-Python BFS/Dijkstra; chart evaluator vs independent margin verifier; geometry engine vs independent z-order/margin checker). The entire batch is rejected if they disagree.
- **Separate layout checks & clean vs explanation PNGs:** Validates bounds, label fit, clearance, crossing avoidance, and strict visual separation margins (`>= 4` units from threshold lines, `>= 70 px` spatial leads, `>= 400 px²` occlusion overlap). Produces:
  - A **clean question PNG** (`/api/tasks/{id}/image`, named `{opaque_id}.png`) with embedded legend and **zero answer overlays** (model-input image).
  - A separate **explanation PNG** (`/api/tasks/{id}/explanation`) shown only inside the collapsible Reference Answer panel.
- **Family-aware redraws:** `/api/tasks/{id}/views` redraws a verified task from its saved data with that family's own renderer. A redraw never edits pixels. Examples: bars drawn horizontally (the question then asks for the longest bar), a transposed table, a car facing right with the same wheelbase, candlesticks as OHLC bars, a river gauge in feet, a flood moved onto another road, and a lab value pushed into a different range. Each transform returns a new specification and a note. Where the change alters the answer (flood moved, lab result, shifted seismogram, chest marker moved, river level changed), the new key is derived from the transform. Every redraw passes the layout check and both verifiers again, and river gauges also have their rendered PNG re-read. Unverified tasks get no redraws. On the workspace redraws are for inspection only; the [Understanding study](#understanding-study) saves them as tasks of their own and grades models on them.
- **A third network verifier that reads only pixels:** `backend/families/network_pixels.py` never sees the graph. It finds device boxes by their fill colour, identifies Computer A and Server B by matching the renderer's own glyphs, classifies each straight stroke between neighbouring boxes as solid, dashed or absent, and runs its own search. NetworkX and BFS show the data and the code agree; this shows the picture a model receives says the same thing. All 151 saved reachability and failover images read back to their saved key, every new reachability or failover task must pass it before it is saved, and the audit repeats the check.
- **Dataset export & persistence:** Experiments, tasks, verification evidence, and rejections persist in SQLite (`ekayantra.sqlite3`) and `backend/data/images/`. Generated batches can be exported as JSON (`/api/experiments/{id}/export`) or deleted (`/api/experiments/{id}`).
- **Honest evaluation status:** Saved test-fixture runs are labeled as fixtures, uploads count as verified only after you confirm each reference answer, and model evaluation is available for backend-generated experiments when configured.

## How data moves through EkaYantra

```mermaid
sequenceDiagram
    participant UI as Next.js dashboard
    participant API as FastAPI backend
    participant Store as SQLite and PNGs
    participant Model as Selected vision model
    UI->>API: Generate from family, settings, and seed
    API->>API: Generate graph, verify with NetworkX and BFS, render PNGs
    API->>Store: Save tasks, clean PNGs, proof PNGs, and answer evidence
    API-->>UI: Return experiment ID
    UI->>API: Start a model run
    loop Each task
        API->>Store: Read the saved clean PNG
        API->>Model: Send PNG, question, and response instructions
        Model-->>API: Return answer and reported usage
        API->>API: Grade locally against the verified answer
        API->>Store: Save response, grade, latency, and usage
        UI->>API: Poll saved run status
        API-->>UI: Return results and progress
    end
```

The model request is stateless. The answer key, graph data, and proof PNG stay
on the backend. Viewing a saved experiment loads its results from SQLite.

## Local Development

### 1. Start the Python Backend (FastAPI + NetworkX + Pillow)

From the `ekayantra` folder:

```bash
python -m venv backend/.venv
# Windows PowerShell:
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
backend\.venv\Scripts\python.exe -m uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8000
```

On macOS/Linux, replace `backend\.venv\Scripts\python.exe` with `backend/.venv/bin/python`.

### 2. Start the Next.js Frontend

In a second terminal, from the `ekayantra` folder:

```bash
npm install
npm run dev
```

Open `http://localhost:3000`. Next.js proxies `/api/*` requests to `http://127.0.0.1:8000/api/*` (configurable via `BACKEND_URL`).

### 3. Run Tests & Checks

```bash
backend\.venv\Scripts\python.exe -m pytest -v
npm run lint
npx tsc --noEmit
npm run build
```

## Sales chart and scene demo

1. Open **Create experiment** and use **Select image family**. For synthetic tasks, **Preview first task** renders the selected settings locally. **Generate tasks** saves the batch.
2. Select **Financial charts → Use my data → Load sample**. Choose **Largest increase**, then **Preview chart → Verification proof**. January, February and March 2026 have INR 40,000, 55,000 and 50,000 in order. February has the highest sales and the largest increase (INR 15,000). Choose **Save task** and reopen it in **Task library**. The backend also accepts two tab-separated spreadsheet columns. Use a month and year, 2–12 rows, and up to two decimal places. Tied answers are withheld. Increases compare adjacent displayed observations.
3. Select **Object scenes → Describe a scene**. Generate one image, then open **Verification proof** and draw an oval around the subject. Keyboard users can enter four percentage bounds. Enter the visible question and answer, check the confirmation, and save the review. Both preview tabs show the saved scene immediately. The green outline and proof text appear in the review. **Edit review on a copy** reuses the same image without calling FLUX and preserves the original run history.
4. Open **Models**, select a saved set and open its evaluation. Check the planned call count and select the exact configured vision model. Saved runs include raw answers and separate counts for grading and request failures. Expand **Failure analysis** to inspect the clean input and answer evidence. A fresh installation starts with an empty run history.
5. For a fully local rehearsal, run the mock server described below. It draws a black cat, returns scripted chart and scene answers, and labels the providers as mocks. The real network comparison and its frozen manifest are documented below.

Custom charts use `backend/families/monthly_sales.py` and the existing financial chart dispatcher and atomic generation service. Scene review and normalized oval coordinates are in `backend/described_scenes.py`. The corresponding forms are under `src/components/experiments/`. Uploaded screenshots in the library remain unverified.

## Private provider settings for local development and Docker

For the local FastAPI server, edit **`backend/.env.local`** in the project folder. Preserve any entries already there. The server reads settings at request time. Environment values take precedence. Enter one setting per line, with your own values in place of the placeholders.

```dotenv
OPENROUTER_API_KEY=<your-rotated-openrouter-key>
EKAYANTRA_VISION_MODELS=nvidia/nemotron-3.5-super-vl:free
EKAYANTRA_FREE_ONLY=1
CLOUDFLARE_ACCOUNT_ID=<your-cloudflare-account-id>
CLOUDFLARE_API_TOKEN=<your-rotated-workers-ai-token>
```

To configure two models, use a comma-separated list on **one** line, for example `EKAYANTRA_VISION_MODELS=nvidia/nemotron-3.5-super-vl:free,<another-model-id>:free`. Endpoint availability depends on the provider. The Models page shows current configuration and dated results of checks made by the backend. Refreshing it uses no model calls.

For Docker, copy `.env.example` to **`.env.local`** beside `compose.yaml`, enter the same settings and run `docker compose --env-file .env.local up --build`. Recreate the backend container after changing Compose environment values. Both private files are excluded from Git and Docker build contexts.

## Evaluate vision models

Set these variables in the backend environment before starting FastAPI:

| Variable | Value |
| --- | --- |
| `OPENROUTER_API_KEY` | Your OpenRouter API key |
| `OPENROUTER_API_KEYS` | Optional comma-separated key pool in priority order. Takes precedence over the single key. |
| `EKAYANTRA_VISION_MODELS` | Comma-separated OpenRouter model IDs supporting image input |
| `EKAYANTRA_FREE_ONLY` | Set to `1` to allow explicit `:free` model IDs only and require zero-priced provider routes. Compose defaults to `1`. |

Open a generated experiment and select **Evaluate experiment**. Each run makes one
[Responses API](https://openrouter.ai/docs/api/api-reference/responses/create-responses)
request per task with the question and the clean PNG as a base64 data URL.
Generated benchmark tasks also include their answer-format instructions and
assumptions. Controlled Network Benchmark and human-reviewed scene evaluations
send the saved question as written alongside the clean image.
Each request is stateless, with `store: false` and no previous
response ID. OpenRouter usage
may incur charges. Run another configured model on the same experiment to compare
results. Predictions, scores, latency, provider-reported usage, and possible
network-reading mistakes are saved in SQLite. Failed requests and unscorable
answers are counted separately. Interrupted runs preserve the results already
saved and can be followed by a new run.

With a key pool, an invalid key or an explicit per-key credit limit switches
the next task to the next key. The failed request stays in the run and uses one
call. An account or provider rate limit stops the run until the limit resets.
To enter the pool in PowerShell without writing the values into a command, run:

```powershell
$poolSecret = Read-Host 'OpenRouter keys in priority order, separated by commas' -AsSecureString
$env:OPENROUTER_API_KEYS = [System.Net.NetworkCredential]::new('', $poolSecret).Password
Remove-Variable poolSecret
```

Use **Download benchmark ZIP** to run the questions and clean PNGs outside
EkaYantra. **Export JSON** includes the reference answers and saved model results.

## Describe a scene

Open **Create experiment**, select **Object scenes**, then choose **Describe a
scene**. Enter a description and click **Generate scene**. The backend sends
one request to [Cloudflare FLUX](https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/)
with the trimmed prompt and four steps. The returned image is stored as a PNG.

The image starts as **Needs review**. Inspect it, enter a question and short
reference answer, mark the object in Verification proof, then check the confirmation box and select **Confirm
answer**. **Human-verified** scenes can use the existing OpenRouter evaluation
flow. Evaluation receives the image and reviewed question, while the reference
answer stays in SQLite for grading. Generating another image creates a new
scene and review.

A reviewed question has no fixed list of answers, so a reply may be a sentence. It is correct when it contains the reviewed answer as whole words and nothing competing with it: "They appear to be female, with long hair" answers "female". A reply that names both options of an "A or B" question, a second colour or count, a negation ("not female") or a hedge ("maybe") is not. Common synonyms count: "woman", "girl" or "lady" answers "female", "gray" answers "grey", and "two" answers "2". The broad answer accepts the narrower word, not the other way round, so "girl" does not answer "woman"; and a reply that also names the opposite ("a woman next to a man") is not counted.

### Configure Cloudflare locally

Use a rotated token scoped to the account with Workers AI access.
To stay within a zero-spend setup, use the Workers Free plan, which returns a
quota error when the daily free allocation is exhausted.
For the local Python backend, create `backend/.env.local` and enter:

```dotenv
CLOUDFLARE_ACCOUNT_ID=<your-account-id>
CLOUDFLARE_API_TOKEN=<your-rotated-token>
```

Save the file and retry on the same page. The backend reads this private file
when it handles a scene generation request. No server restart is needed for
changes to the file. Leave out the angle brackets and keep the file local.

Alternatively, set the variables in the same PowerShell terminal that starts
FastAPI. Process environment values take precedence over the local file:

```powershell
$env:CLOUDFLARE_ACCOUNT_ID = Read-Host 'Cloudflare account ID'
$sceneToken = Read-Host 'Rotated Cloudflare API token' -AsSecureString
$env:CLOUDFLARE_API_TOKEN = [System.Net.NetworkCredential]::new('', $sceneToken).Password
Remove-Variable sceneToken
.\backend\.venv\Scripts\python.exe -m uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8000
```

Start the frontend in a separate terminal using **Local Development** above.
For Compose, copy [`.env.example`](.env.example) to `.env.local`, fill the two
Cloudflare entries there, and run `docker compose --env-file .env.local up --build`.
The local file is ignored by Git and Docker's build context. Cloudflare
credentials are used by the Python backend.

## Controlled Network Benchmark

In **Create experiment → Network diagrams → Experiment mode**, select
**Controlled Network Benchmark**. Use the name `Controlled Network Benchmark`,
difficulty **Medium**, seed `controlled-demo-v1`, and **4** comparison sets.
Each set uses one question and four diagrams in this order: original,
rearranged, essential link failure, and failure with a surviving route. The
two failures use the original positions and the same dashed-link convention.
NetworkX and independent BFS must agree on **Yes, Yes, No, Yes** before saving.

The experiment freezes the ordered questions, per-set seeds, and clean PNG
hashes before evaluation. Each run records the same fingerprint. Verify
the saved experiment or reproduce the frozen set with:

```powershell
.\backend\.venv\Scripts\python.exe -m backend.benchmark --base-url http://127.0.0.1:3000 --manifest benchmarks/controlled-network-benchmark-v1.json
.\backend\.venv\Scripts\python.exe -m backend.benchmark --base-url http://127.0.0.1:3000 --manifest benchmarks/controlled-network-benchmark-v1.json --experiment-id <EXPERIMENT_ID>
```

Open the saved experiment and evaluate one named model at a time. The frozen
set plans 16 requests per model and 32 for two models. The mock server below
adds `mock/no-on-failure` and `mock/always-yes` for an offline rehearsal.
The first mock looks for the inactive-link colour in the clean PNG. Both
models should pass four layout pairs. The first should pass all four essential
failure pairs and zero backup pairs. The second should have the opposite
failure-pair scores. A pair needs two graded responses to be scorable and
two correct responses to pass.

Use **Reveal proof** to see the failed link, the devices that remain reachable,
and any surviving route. **Download benchmark ZIP** contains the clean PNGs
and questions. **Export JSON** contains the verification evidence, response
text, grades, and reported usage. Example exports are in
[`submission/controlled-network-benchmark/`](submission/controlled-network-benchmark/).

### Offline evidence package

Open the saved Controlled Network Benchmark and select **Download offline evidence**.
Extract the ZIP and open **review.html** in a browser. Each set shows its four
clean diagrams and saved model replies. Use **Reveal proof** under a diagram
to see the annotated image, verified answer, and explanation. **findings.md**
reports the observed counts and links to an example in the review page. The
viewer and findings label mock runs as test data. You can also open the
saved experiment in EkaYantra and use its **Reveal proof** button.

From the project directory, after installing the backend dependencies, verify
the original ZIP offline:

```powershell
Remove-Item Env:OPENROUTER_API_KEY, Env:OPENROUTER_API_KEYS, Env:CLOUDFLARE_API_TOKEN -ErrorAction SilentlyContinue
.\backend\.venv\Scripts\python.exe -m backend.judge_package submission/controlled-network-benchmark/judge-package-mock.zip
```

Supply your downloaded ZIP path in place of the sample path. The verifier
checks clean and proof image SHA-256 hashes and recomputes accuracy and pair
counts from the raw replies and answer key. It exits with an error if an
image, a grade, or a stored total differs. It makes no provider requests.

## Network comparison demo

Open **Create experiment**, select **Network diagrams**, then choose **Network
comparison**. Choose a seed and 1 to 8 comparison sets. Each set has three tasks
with the same Reachability question:

- **Original:** Computer A can reach Server B.
- **Rearranged:** The network is rotated, with the same nodes, active links, and
  answer.
- **Link failure:** One link on the original reference path becomes inactive.
  Successive sets alternate between a critical link and a working backup route.

Choose **Reveal proof** to see the verified answers and separate proof PNGs.
Select two saved model runs to compare their per-task responses and scores.
Task accuracy uses graded responses as its denominator. A pair is scored when
both answers are gradable and passes only when both are correct. The dashboard
shows how many eligible pairs could be scored. Possible explanations describe
answer patterns that match a reading mistake.

The frozen demo uses **Medium**, seed **`innodata-demo-v1`**, and **4 sets
(12 tasks)**, including two critical links and two backup routes. The
[manifest](benchmarks/network-comparison-v1.json) fixes the generator version,
question text, and SHA-256 of every clean PNG. From the repository folder with
the app running, generate or verify the benchmark:

```powershell
.\backend\.venv\Scripts\python.exe -m backend.benchmark --base-url http://127.0.0.1:3000
.\backend\.venv\Scripts\python.exe -m backend.benchmark --base-url http://127.0.0.1:3000 --experiment-id <EXPERIMENT_ID>
```

Use the active frontend or backend port as `--base-url`. The first command
creates the frozen configuration through the generation API and checks the
hashes. The second checks a saved experiment created through the form. Export
JSON for the linked variants, reference answers, per-model responses, and
scores. The benchmark ZIP holds the clean questions and images for evaluation.

### Verify with a mock provider

Use a separate PowerShell terminal for the mock backend. Supplying a dedicated
data directory keeps saved mock runs available across restarts:

```powershell
$env:EKAYANTRA_MOCK_DATA_DIR = Join-Path (Get-Location) '.runtime/comparison-mock'
.\backend\.venv\Scripts\python.exe -m uvicorn backend.tests.mock_app:create_mock_app --factory --host 127.0.0.1 --port 8311
```

Start the Next.js frontend in another terminal. Stop any other Next.js dev
process for this folder first.

```powershell
$env:BACKEND_URL = 'http://127.0.0.1:8311'
npm.cmd run dev -- --hostname 127.0.0.1 --port 8310
```

Open `http://127.0.0.1:8310`, create the frozen demo, and evaluate both
`mock/vision-a` and `mock/vision-b`. Results are labeled **Mock provider**.
These runs simulate scoring, unscorable answers, missing responses, and a
request failure.

## Live pilot setup

Set the key in the backend PowerShell terminal and start the normal FastAPI
app. Use a different port if 8000 is already occupied.

```powershell
$env:OPENROUTER_API_KEY = '<YOUR_OPENROUTER_KEY>'
$env:EKAYANTRA_FREE_ONLY = '1'
$env:EKAYANTRA_VISION_MODELS = 'nvidia/nemotron-3.5-super-vl:free'
.\backend\.venv\Scripts\python.exe -m uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8000
```

The small live pilot is the same 10-task Reachability experiment for each
model, for at most 20 requests. Treat the 12-task frozen comparison as a
separate run when budgeting. Each result records the model ID, raw assistant
text, normalized answer, grade, latency, and usage when reported.

For a zero-spend run, set these variables in the same backend terminal before
starting FastAPI. Keep the OpenRouter key in the backend environment.

```powershell
$env:EKAYANTRA_FREE_ONLY = '1'
$env:EKAYANTRA_VISION_MODELS = 'nvidia/nemotron-3.5-super-vl:free,<another-model-id>:free'
```

Run one model at a time on the same frozen experiment. Free endpoints can run
out of capacity, so the saved results retain errors and missing tasks.

## Submission evidence and offline review

Extract **EkaYantra-submission.zip** and open **review.html**. Choose **Inspect one failed link and two real replies**, open **Show saved model replies**, then **Reveal proof**. The offline review requires only a browser.

On the eight failed-link images, Groq Qwen scored 8/8 and OpenRouter Nemotron scored 3/8. Across all 16 images, both models supplied gradable replies on 14. Open **Matched hosted model results** for the denominators, exclusions and saved runs.

The **AI visual audit** records an image-only read before opening the item key. All 16 answers matched, and all 12 written routes used active links.

### Earlier OpenRouter run

The **live Controlled Network Benchmark** uses 16 frozen diagrams. OpenRouter received 16 requests under the 32-request cap, with zero retries. Nemotron attempted 16 and scored 13/14 graded. Two essential-link responses reached the output-token limit. Nemotron reported $0 across 16 responses.

| Nemotron comparison | Correct or passed | Graded or scorable | Eligible |
| --- | ---: | ---: | ---: |
| Rearrangement pairs | 4 | 4 | 4 |
| Essential-link pairs | 2 | 2 | 4 |
| Backup-route pairs | 3 | 4 | 4 |
| All failed-link diagrams | 5 | 6 | 8 |

In this earlier run, Nemotron attempted all eight failed-link diagrams. It answered two of two graded disconnections correctly and three of four backup cases correctly. In Set 4, it answered No even though Computer A could still reach Server B through Routers 4, 5 and 8. The balanced eight-diagram subset gives always-Yes 4/8, compared with 12/16 overall.

From the repository root, the historical standalone controlled packages can also be checked with these commands.

```powershell
python -m backend.judge_package submission/controlled-network-benchmark/judge-package-live.zip
python -m backend.judge_package submission/controlled-network-benchmark/judge-package-mock.zip
```

The completed historical live pilot covers the same 10 tasks for both models: GPT-4o mini scored 7/10, Gemini 2.5 Flash Lite scored 6/10. The Controlled mock review demonstrates two simulated response rules.

### Earlier three-diagram comparison

The earlier frozen comparison uses four sets and 12 unique clean images. The runs
below used the same frozen input and a zero-price routing ceiling.

| Free model | Correct / graded | Unscorable | Failed requests | Missing | Layout pairs | Critical pairs | Backup pairs |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| Nemotron 3.5 Super VL | 9 / 9 | 2 | 1 | 0 | 1 passed / 1 scored / 4 eligible | 0 / 2 scored | 2 passed / 2 scored / 2 eligible |

Nemotron returned one HTTP 502 and two unscorable
responses. OpenRouter reported a total cost of $0. In Set 2, Nemotron
correctly answered Yes on all three variants, including the link failure.
The proof shows the surviving route.

### Saved studies in a fresh install

`backend/seed/` holds every generated study, task image, proof, model run and investigation from the development database. Uploaded images are left out because they can contain a person's own files. When the backend starts and its data folder has no database, it copies the seed in, so a fresh clone, the extracted submission `source` folder and a new Docker volume all open with the same saved evidence. Start the backend and frontend as in **Local Development**, then open
`http://localhost:3000/experiments/50f397ee07034b9b922d8d6743ef76b2`
to review the saved hosted comparison. Set `EKAYANTRA_SEED_DIR` to use a different seed. Refresh the seed after new runs with `python -m backend.snapshot`.

## Running with Docker Compose

From the `ekayantra` folder, run both the frontend and backend together with persistent storage (`experiment-data:/data` volume):

```bash
docker compose up --build
```

Then open `http://localhost:3000`. The first start fills the empty volume from `backend/seed`. New records and PNG images remain in the `experiment-data` Docker volume across container restarts. The backend image also carries `benchmarks/` and the two evidence JSON files the Method page reads. To use provider keys, copy `.env.example` to `.env.local` and run `docker compose --env-file .env.local up --build`; if the keys are already in `backend/.env.local` from local development, pass `--env-file backend/.env.local` instead. Without keys, saved studies, runs and proofs still open, and the investigation screens say that no model is connected. Port 3000 is bound to `127.0.0.1`, so other devices on the network cannot reach the app or spend your provider quota. Verified on 5 December 2026 with Docker Desktop 4.101.0 (engine 29.10.1, WSL2) on Windows 11: both images built, the backend passed its health check, a fresh volume seeded all the saved experiments and images (102 and 884 at that time; the sample data now holds 143 and 1,426), and every page, the study APIs and the six audit checks responded through the frontend container. Re-checked on 6 December 2026 from a fresh clone of the GitHub repository with no keys: both images built, the backend passed its health check, the empty volume seeded all 143 saved experiments, and the workspace, Create, Task library, Method, Models, benchmark, investigation and described-scene pages all returned 200 through the frontend container.

## Folder Guide

```text
ekayantra/
├── compose.yaml              # Multi-service Docker Compose setup with persistent volume
├── Dockerfile                # Production Next.js standalone container
├── next.config.ts            # Next.js config (/api rewrite + standalone output)
├── package.json              # Frontend dependencies and scripts
├── pytest.ini                # Test discovery limited to backend/tests
├── benchmarks/               # Frozen manifests: network benchmark, holdout, comparison, cross-family, understanding, teach-v1
├── kaggle/                   # teach_a_model.py: the Kaggle notebook that fine-tunes SmolVLM for Teach a Model
├── submission/               # Problem brief, audits, evidence JSON, and judge ZIPs
├── backend/
│   ├── Dockerfile            # Python 3.12 FastAPI + NetworkX + Pillow container
│   ├── requirements.txt      # Pinned Python backend dependencies
│   ├── main.py               # FastAPI app factory; seeds an empty data folder
│   ├── routes.py             # All /api endpoints (see Backend HTTP inventory)
│   ├── service.py            # Atomic batch generation, idempotency, and rollback
│   ├── generation.py         # Dispatcher for all 25 families and 41 question types
│   ├── verification.py       # Dual independent answer verifier dispatcher
│   ├── rendering.py          # Layout constraint & PNG renderer dispatcher
│   ├── storage.py            # SQLite persistence (experiments, tasks, runs, rejections)
│   ├── snapshot.py           # Builds backend/seed and seeds fresh installs
│   ├── comparison.py         # Linked network variants and pair metrics
│   ├── benchmark.py          # Frozen benchmark reproduction and image checks
│   ├── evaluation.py         # OpenRouter and local adapters, run loop, local grading
│   ├── groq_vision.py, nvidia_vision.py  # Hosted provider adapters
│   ├── hosted_benchmark.py   # Frozen 16-diagram hosted runner
│   ├── cross_family.py       # Every family on hosted models: generate, verify, run, report
│   ├── investigations.py, challenge.py  # Blind vs. Sighted, Show Me the Route, Judge's Challenge
│   ├── views.py              # Family-aware redraws, re-verified before display or saving
│   ├── understanding.py      # Understanding study: redraw tasks, repeat ask, text only, report
│   ├── teach.py, teach_card.py  # Teach a Model: frozen split, Kaggle export, grading, dataset card
│   ├── trust_audit.py        # Trust Audit: tricky replies, saved-grade replay, no-look rules, kappa
│   ├── headline.py           # Headline numbers and hard questions, generated from saved results; --check guards the README
│   ├── text_inputs.py        # The image's facts as text, with no answer fields
│   ├── described_scenes.py, imports.py  # FLUX scenes with human review; Excel and image uploads
│   ├── judge_package.py, visual_readback.py  # Offline review pages and verifier
│   ├── submission_audit.py, package_submission.py  # Requirement audit and release ZIP
│   ├── seed/                 # Portable saved studies (generated by snapshot.py)
│   ├── families/             # One module per family group, e.g. networks.py, charts.py,
│   │                         # bar_pie.py, tables.py, flowcharts.py, grids.py, scenes.py,
│   │                         # applied_visuals.py, field_images.py, river_gauges.py, monthly_sales.py,
│   │                         # network_pixels.py (reads network answers from the PNG alone)
│   └── tests/                # pytest suite, plus mock_app.py for offline rehearsal
└── src/
    ├── app/                  # App Router pages: /, /experiments/new, /experiments/[id], /tasks, /method, /teach, /models
    ├── components/           # Workspace, generator forms, evaluation, investigations, Method evidence
    ├── data/fixtures.ts      # Built-in sample fixture examples and family metadata
    ├── lib/                  # Backend API client, hooks, and localStorage helpers
    └── types/ekayantra.ts    # TypeScript models for experiments, tasks, and evidence
```

### Offline vision evaluation on Windows

The CPU runtime and models on this PC are installed under `.runtime/local-vision`. Set `EKAYANTRA_LOCAL_VISION=1` in `backend/.env.local` for the native Python backend. To start both models, run one command in each PowerShell terminal from the project directory:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-local-vision.ps1 -Model Qwen -Port 8340
powershell -ExecutionPolicy Bypass -File .\start-local-vision.ps1 -Model SmolVLM -Port 8341
```

Refresh a saved experiment and select **Qwen3-VL 2B Instruct** or **SmolVLM 500M Instruct** under **Run evaluation**. You can also run either server alone. The backend detects the models on its two loopback ports. Offline cards show which server needs to start. Local evaluation sends the clean PNG and question to the selected process on this computer and uses the same grader and saved results as hosted evaluation.

To reproduce the install, extract the Windows x64 CPU zip from [llama.cpp b12870](https://github.com/ggml-org/llama.cpp/releases/tag/b12870) into `.runtime/local-vision/bin`. Put both `SmolVLM-500M-Instruct-Q8_0.gguf` and `mmproj-SmolVLM-500M-Instruct-Q8_0.gguf` from [the model repository](https://huggingface.co/ggml-org/SmolVLM-500M-Instruct-GGUF/tree/72e986006ef53e37cdd3f6d4241c90b0f01df376) into `.runtime/local-vision`. Put `Qwen3VL-2B-Instruct-Q4_K_M.gguf` and `mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf` from [Qwen's pinned GGUF revision](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/tree/52d6c8ffea26cc873ac5ad116f8631268d7eb503) beside them.

## Applied visual benchmarks

Open **Create experiment → Select image family** to generate laboratory reports, ECG rhythm strips, chest X-ray phantoms, cold-chain logs, air-quality maps, flood extent maps, water-quality reports, assembly inspections, electricity demand charts, solar thermal panels or accessible floor plans. Choose a seed to repeat a case. In a saved experiment, open the reference answer to compare the clean input with the proof. Model responses and grades appear under Run evaluation.

With the backend running, run this command from the project directory to create three synthetic examples per family and evaluate the 33 images on the active local vision model. Omit the last flag to generate images only. This command reuses its saved experiments and runs when repeated on the same database with the same model.

```powershell
.\backend\.venv\Scripts\python.exe -m backend.seed_applied --port 8332 --evaluate-local
```

The generator stores the seed, clean PNG hash, construction target and an answer recalculated from the saved observations. The clean and proof renders both undergo canvas-margin and nonempty observation-area checks. For example, the lab solver compares decimals against the inclusive interval on the image. The ECG solver counts saved peak positions strictly between the markers. The chest phantom solver locates a deliberately inserted bright disk by its image coordinates. Sample reports and waveforms are drawn locally. The field-images-v2 tasks use the reference backgrounds described below. These scores measure visual reading on artificial examples. Clinical performance would require a separately validated benchmark.

### Medical source notes

- [MedlinePlus guide to lab results](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/) explains why reference ranges vary by laboratory and why the interval on the report matters. The task uses the interval and units printed on each synthetic report.
- [MIT-BIH Arrhythmia Database](https://physionet.org/content/mitdb/1.0.0/) describes reference beat annotations for recorded ECGs. Our teaching strips use generated waveforms with known peak positions and ask a counting question.
- [VinDr-CXR](https://physionet.org/content/vindr-cxr/1.0.0/) documents radiologist-labeled chest radiographs. The original v1 experiment used a schematic phantom. The v2 experiment uses a public CC0 radiograph with a known simulated insert. Neither experiment uses VinDr-CXR records.

Implementation and seed entry points are `backend/families/applied_visuals.py` and `backend/seed_applied.py`.


### Field images and earthquake seismograms

Under **Create experiment**, choose **Chest X-ray phantoms**, **Air-quality maps**, **Flood extent maps** or **Earthquake seismograms**. Each saved task includes a clean PNG, its hash and a separate proof. Use the theme button in the workspace header to save a light or dark preference on this device. Image pixels retain their original colours in both themes.

- The chest background is a resized copy of Stillwaterising’s [PA chest radiograph (CC0)](https://commons.wikimedia.org/wiki/File:Chest_Xray_PA_3-8-2010.png). Every case uses the same background with a seeded synthetic insert. The question checks localization in image region A or B.
- The map background covers 87.7–90.5° E and 21.4–22.8° N. It uses [NASA GIBS Terra/MODIS corrected reflectance](https://www.earthdata.nasa.gov/data/tools/global-imagery-browse-services-gibs) from 14 January 2024 and regional river centerlines from [Natural Earth](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/). Both layers are bundled for offline rendering. The station readings, flood boundary and lettered roads are simulated. The answer checker intersects each road with the saved flood polygon.
- The seismogram is a reproducible simulated trace with three 10-second windows. The verifier searches the stored samples for the largest absolute amplitude. Its proof marks that peak.

From the project directory, with the backend and local vision model running, reproduce the four three-task sets using:

```powershell
.\backend\.venv\Scripts\python.exe -m backend.seed_applied --families chest-phantoms air-stations flood-maps earthquakes --evaluate-local
```

### Solar inspection and saved task reviews

The solar-camera-v2 renderer draws a simulated infrared inspection with perspective panel frames, cell boundaries, surface texture, a local hotspot and a temperature palette. Each panel has a saved peak reading. The question asks which panel has the highest reading, and its proof outlines the winning panel. The images are simulated thermal camera views.

In a saved experiment, select **Run details & task review** or **Failure analysis**. Each response has its own reloadable URL at `/experiments/{experimentId}/review/{runId}/{taskId}`. The page contains the model answer, verified answer, exact input PNG with a hash guard, separate proof, raw reply, verification evidence, run coverage, model IDs, usage and settings. Task links open other responses from the same run, including correct, incorrect and missing responses.

Generate and locally evaluate the three solar examples using:

```powershell
.\backend\.venv\Scripts\python.exe -m backend.seed_applied --families solar-thermal --evaluate-local
```

### Import from Excel or your own images

Create experiment opens a searchable collection of family cards with saved-image thumbnails. Choose Generate tasks, Import spreadsheet (financial charts), Describe a scene (object scenes), or Upload images (every family).

For charts, upload an .xlsx workbook under 4 MB, select a worksheet, then map period and amount columns. The first populated row supplies headers. Excel dates become month/year labels. Apply columns to the editable table, preview the chart and reference calculation, then save. Charts support 2–12 monthly observations and highest, lowest and largest-increase questions. Formula values must be saved in Excel before import. Workbooks are read transiently. The selected observations persist with the chart.

For images, choose individual files or a folder. Batches support 1–25 PNG, JPEG or WebP images, up to 4 megapixels per image, 8 MB per file and 36 MB total. Folder import filters supported files. Enter a question and reference answer for each picture and confirm the answer. Editing either field clears confirmation. The backend requires every confirmation before saving. Images are normalized to PNG and saved with hashes and human-review provenance. Uploaded tasks carry Human-verified labels and use the existing evaluation flow.

Import endpoints are /api/charts/workbook and /api/images/import in backend/imports.py. Interface components are FamilyPicker, WorkbookImport and ImageImport under src/components/experiments.

### Three ways to investigate a Controlled Network Benchmark

Open a saved benchmark and follow the investigation link in Run evaluation. The investigation page has Blind vs. Sighted, Judge’s Challenge and Show Me the Route.

Blind vs. Sighted requires the frozen four-set benchmark with eight failure diagrams and verified 4 Yes / 4 No balance. Review request plan shows the exact model, saved visible replies that match, and new request count. The first run on the existing records needs 16 new requests because those records lack exact prompt provenance. A later run can need 8 new requests if all eight visible signatures match. Hidden PNGs are uniform neutral RGB at the clean image dimensions. Prompts, model, provider, settings, hashes and reproducible mixed order are saved. The screen reports condition coverage and accuracy change only over pairs with two scorable answers. Abstentions remain visible.

The local model uses its current exact model ID. Hosted investigations require EKAYANTRA_FREE_ONLY=1 and an explicitly configured free model. Every launch uses the plan button and then a deliberate Run N requests action. There are zero automatic retries. Resume sends only unattempted items. An interrupted in-flight attempt is retained as a failed request with unknown outcome to prevent duplicate calls. The normal Yes/No benchmark and investigation results have separate storage and scoring.

Judge’s Challenge has two kinds of round. **Network pairs** use two clean failure diagrams from the same frozen set, hide the answers until the visitor chooses, then show both proof images and the existing model replies. Models answered the individual Yes/No questions, while the visitor chooses between two diagrams, and positions alternate between sets. **Image-family rounds** cover every other verified family saved in the workspace: charts, candlesticks, tables, blueprints, scenes, lab reports, seismograms, flood maps, river gauges, chest phantoms and the rest. Each round shows one clean image and its question. The visitor answers with buttons when the answer set is closed (Yes/No, Below/Within/Above, Higher/Lower, letters, cell colours, decision outcomes) or types a number. **Reveal proof** marks the guess against the verified key and shows the proof image and any saved model replies for that task, with model names and run dates. Family chips and **⤮ Random family** let a judge move between families. The website version links images from the API and offers up to four rounds per family. The self-contained challenge.html in the judge ZIP, linked from review.html, embeds two rounds per family with their images and works directly from disk.

Show Me the Route sends a separate route prompt. The checker preserves a clear verdict even if a route is malformed, accepts any legal walk, checks direction and failed links, and counts missing paths among correctly answered Yes cases. The model-route view marks the first invalid hop. Dashed magenta lines identify a proposed edge that does not exist. A red cross identifies an invalid hop. These overlays are displayed only in the review.

A real local run of Qwen3-VL 2B on 6 December (16 requests) answered Yes to all eight blank images, which scores 4/8, and scored 3/8 with the diagrams visible. On these eight diagrams the model did no better with the image than without it. Eight diagrams are a small sample. Earlier development demonstrations remain saved and are labeled Fixture responses. Real local and hosted model results retain their origin labels. Existing real local benchmark runs remain visible inside the judge challenge.

Implementation lives in backend/investigations.py, backend/challenge.py and src/components/experiments/Investigations.tsx. Focused regression tests live in backend/tests/test_investigations.py. The workspace redraws live in backend/views.py and src/components/experiments/BenchmarkHero.tsx, and backend/tests/test_views.py checks that every redraw passes verification, that answer-changing redraws carry the new key, and that a misdrawn river-gauge PNG is rejected.

From the project directory, verify the exported ZIP without provider credentials using:

    .\backend\.venv\Scripts\python.exe -m backend.judge_package submission/investigations-judge-package.zip

The verifier checks benchmark inputs and scores as well as investigation input hashes and saved grades. Extract the ZIP, open review.html, and choose Try the judge’s challenge. It needs no running app.

A 60-second demonstration can open the benchmark, select Judge’s Challenge, choose a network and reveal the route proof. Then show the saved Qwen and SmolVLM replies, open Blind vs. Sighted to compare the real local run with the image hidden and visible, and switch to Show Me the Route to check each hop of the saved Qwen routes. Real investigation runs can be launched from Review request plan when a configured model is available.

### Holdout and focused route evaluation

The holdout manifest is benchmarks/controlled-network-holdout-v1.json. It fixes four independently generated network topologies and all 16 input PNG hashes before inference. Local Qwen used the same one-word answer instruction, temperature and output ceiling on the primary and holdout sets.

Under Show Me the Route, choose Failed-link diagrams to check only the essential-failure and surviving-backup variants. A four-set benchmark schedules eight requests. All diagrams keeps the original full-benchmark route workflow. The offline evidence package puts the saved real route example beside its exact clean image and proof.

Run python -m backend.package_submission from the project root to refresh the submission. Open `review.html` in a fresh extraction. It links to the unseen holdout and the hosted comparison. The hosted review shows the jointly graded denominator for all diagrams and for each failed-link subset, with links to every excluded reply. Its `matched-hosted.json` is checked by the offline verifier, which also recomputes NetworkX and BFS answers from the saved graph. To verify the hosted section after extracting, run `python -m backend.judge_package ../evidence/hosted-controlled` from the extracted `source` folder.

### Groq vision evaluation at zero cost

Groq can run the frozen 16-diagram comparison with Qwen 3.8 27B. Confirm the Groq organization is on the Free plan before launching. Set one replacement key in backend/.env.local:

    GROQ_API_KEY=your_rotated_key_here

Preview the plan from the project root:

    .\backend\.venv\Scripts\python.exe -m backend.groq_vision

Add --run-free-plan to launch. The runner sends the exact frozen PNG and the shared Yes/No prompt, spaces calls by 22 seconds, and stops on a provider error. It makes at most 16 calls with zero retries. Results appear in the hosted controlled benchmark under Saved runs and in the refreshed offline evidence package. The command shows the saved result when repeated.

[Groq vision guide](https://console.groq.com/docs/vision) and [Groq rate limits](https://console.groq.com/docs/rate-limits).

If the Groq worker is interrupted, add --resume alongside --run-free-plan after its saved status shows interrupted. The runner keeps saved replies. A request whose outcome could not be recorded remains marked as interrupted and is excluded from the new request plan.

### NVIDIA Build vision evaluation

Create a replacement API key in [NVIDIA Build](https://build.nvidia.com/settings/api-keys) and save it locally in `backend/.env.local`:

```dotenv
NVIDIA_API_KEY=your_replacement_key
```

For Compose, set the same value in the private project-root `.env.local` and run `docker compose --env-file .env.local up --build`. Use a trial account and confirm you have remaining free allowance before starting. Open **Models** to see **NVIDIA Build**, then select **Mistral Large 4** in a verified experiment's **Run evaluation** panel. The panel shows the planned number of requests. The backend uses one request per attempted task and stops on provider errors without retries or paid fallback. The model receives the clean image and question, and the app saves the returned answer and grades it against the reference. Controlled network runs use the same one-word Yes/No instruction as the hosted study.
