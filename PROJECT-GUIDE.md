# EkaYantra — Project Guide for a New Contributor (or Their AI Agent)

> **Read this first if you have zero context.** It explains the problem, the idea, every feature, how each one works, where the code lives, how to run it, and the rules to follow when changing it. The long-form reference is `README.md` (1,000+ lines); this guide is the map.

- **Repository:** https://github.com/Parva-28/EkaYantra
- **Live demo:** https://ekayantra.onrender.com (free server: it sleeps after 15 minutes idle and takes up to a minute to wake)
- **Built for:** Innodata AI Hackathon on Hack2skill, **Track 2: Visual Task Factory**
- **Author:** Parva Chhatrola
- **Budget:** $0. Everything uses free tiers, trial credits or models running locally.

---

## 1. The problem statement

### 1.1 What the hackathon track asks for

Track 2, "Visual Task Factory", asks for **a system that generates visual tasks and verifies how accurately AI understands images**. Teams choose their own image family, application domain and generation approach. The requirements (audited one by one in `submission/REQUIREMENTS-AUDIT.md` and on the Method page) are:

1. Choose an **image family** and a **visual-understanding problem with meaningful practical impact**, and explain the application, why errors matter, and how the synthetic examples represent its real visual challenges.
2. Build an **automated pipeline** that generates **synthetic images**, **questions** about them, and **verifiable reference answers**.
3. **Each task must require visual understanding**: the image, not the question text, must determine the answer, and the image must contain **sufficient evidence** to answer.
4. Include a **reliable method to check each answer**, established **independently of the model being evaluated**.
5. Use the generated tasks to **evaluate frontier multimodal models**.
6. **Investigate their strengths and weaknesses.**

### 1.2 The concrete problem we chose

**Main image family: network diagrams.**

During an IT incident, an engineer looks at a network diagram where one link has failed (a dashed line with a red cross) and must decide: **can Computer A still reach Server B?**

- Seeing a failure symbol is not enough. The failure might cut the server off (an outage), or a **backup route** might still exist.
- A **false "Yes"** hides a real outage. A **false "No"** triggers needless escalation and repair.

So the skill we test is **tracing active links in a picture**, not just spotting a red cross. The diagrams are simplified, and we make no claim about real production networks. The other 24 image families show that the same factory works in other domains.

### 1.3 The deeper question

Beyond networks, the project asks: **does a right answer mean the model really understood the image?** A model can be right by guessing, by leaning on the wording of the question, or by always saying "Yes". EkaYantra is built to separate real reading from lucky answers.

---

## 2. The idea in one paragraph

EkaYantra is a **factory**. Code generates a structured scene (a graph, a chart's data, a table and so on), draws it as a clean PNG, writes a question, and computes the answer **with two independent solvers that must agree**. If they disagree, the whole batch is rejected. The clean image and question go to a vision model. The reply is graded locally against the verified key, and everything is saved: image hash, raw reply, grade, latency and settings. The model never sees the answer, the proof image or the underlying data. Because every image is regenerated from a seed, any result can be reproduced pixel for pixel, and every score on the website links back to its exact image, raw reply and proof.

"EkaYantra" is the project name. Its meaning isn't documented in the repo, so don't invent one.

---

## 3. How it works: the pipeline

```
Generate  →  Reproduce  →  Verify  →  Evaluate
```

1. **Generate** (`backend/generation.py` dispatches to `backend/families/*.py`)
   - Input: family, question type, difficulty, count and a **seed**.
   - Builds a *task specification* (for example the graph's nodes, edges and link states), then a question.
2. **Verify** (`backend/verification.py`)
   - **Primary solver:** for networks, NetworkX computes reachability or route.
   - **Independent solver:** a separately written BFS/Dijkstra in `backend/families/networks.py` that does **not** import NetworkX.
   - **Third check, pixels only:** `backend/families/network_pixels.py` never sees the graph. It finds device boxes by colour, classifies each stroke as solid, dashed or absent, and searches the picture itself. Every reachability and failover image must read back to its saved key.
   - Other families have their own pairs (chart evaluator vs margin verifier, geometry engine vs z-order checker, and so on). Applied families are built toward a seeded target answer, then a separate observation solver recomputes it from the saved readings.
   - **Layout checks:** labels fit, clearance margins hold, nothing crosses, and answers are never ambiguous (for example values at least 4 units from a threshold line, at least 70 px spatial leads).
   - Disagreement means the **whole batch is rejected** and the evidence is saved (`backend/service.py` is atomic, with rollback).
3. **Render** (`backend/rendering.py` + family renderers, Pillow)
   - A **clean PNG**: the only thing a model sees. It has a legend and zero answer marks.
   - A separate **proof / explanation PNG** with the answer overlaid, shown only to humans.
4. **Reproduce** (`backend/reproducibility.py`, `backend/benchmark.py`)
   - Regenerates from the saved seed and compares pixels, SHA-256 hashes and task records.
   - PNG *bytes* match on Windows. On Linux, pixels match but bytes differ because of compression, and the check labels this honestly.
5. **Evaluate** (`backend/evaluation.py` + provider adapters)
   - Sends **only** the clean PNG, the question and a one-line answer-format instruction.
   - One request per task, no retries inside a run.
   - Grades locally: exact match after light normalisation.
   - **Unscorable** replies (rambling, no bare answer) and **failed** requests are counted separately from wrong answers.

---

## 4. The studies and what they found

All results are saved in the repo (`backend/seed`, `benchmarks/`, `submission/*.json`) and shown on the **Method** page. Frozen manifests in `benchmarks/` fix every question and image hash.

### 4.1 Primary study: Controlled Network Benchmark (16 frozen diagrams)

- 4 sets × 4 variants of the *same* network:
  1. **Original:** working route. Answer **Yes**.
  2. **Rearranged:** same links, new positions. **Yes**.
  3. **Essential link failed:** server cut off. **No**.
  4. **Failed link with surviving backup.** **Yes**.
- That gives 12 Yes and 4 No, so **always answering Yes scores 75%**. The 8 failed-link diagrams are split 4/4, which exposes that shortcut.
- **Paired score:** a set counts only if both the essential-failure and backup-failure diagrams are right. This is the same idea as VQA v2's complementary pairs.
- Featured experiment ID: `50f397ee07034b9b922d8d6743ef76b2` (hosted models). The local run of the same set is `51e7ef3b6f794556bcbd29f3dd992375`, and the **holdout** (4 new topologies) is `77fdea2b348b42c9b31a7096d053da79`.

| Model | Frozen 16 | Holdout 16 | Failed-link diagrams (8) |
|---|---:|---:|---:|
| Mistral Large 4 (~1T params, NVIDIA Build) | 16/16 | 16/16 | 8/8 |
| Qwen 3.8 (27B, Groq) | 15/15 graded | not run | 8/8 |
| Nemotron 3.5 Super VL (120B, OpenRouter free) | 7/15 graded | not run | 3/8 |
| Qwen3-VL 2B (local) | 13/16 | 12/16 | 5/8 |
| SmolVLM 500M (local) | 12/16 | 12/16 | 4/8 |

**Headline finding:** SmolVLM scores 12/16 (75%) yet catches **0 of 4 real outages**. It says Yes to everything.

### 4.2 Cross-family study (144 tasks)

- 20 image families, 36 question types, 4 frozen tasks each, 5 models from 0.5B to ~1T parameters.
- Accuracy follows model size: Mistral 99% (137/138 graded), Nano 30B 69%, Qwen3-VL 2B 56%, SmolVLM 37%. Always giving the most common answer scores 49%, so the two smallest models are not reliably reading the images.
- **Tracing connections was the hardest skill** (48% pooled), against 82% for tables and documents.
- **Format discipline is its own weakness:** Nemotron 120B left 22% of replies unscorable.

### 4.3 Difficulty sweep (72 tasks)

Six question types at easy, medium and hard. Mistral stays at 100%. Mid-size models fall (Nano from 79% to 50%), and the small models sit near chance at every level.

### 4.4 Understanding study (256 verified redraws)

This is the most original part of the project.

- Every cross-family task is **redrawn by its own family renderer** (`backend/views.py`). A redraw changes the saved data and renders again; it never edits pixels.
  - 170 redraws **keep every fact**, so the answer must stay the same. Examples: horizontal bars, a transposed table, a rearranged network.
  - 86 redraws **change one visible fact**, so the answer must change. Examples: one link switched, a lab value moved into another range.
- Every redraw passes both verifiers again.
- **Understanding score:** a task counts only if the original **and every redraw** are right.
- **Noise floor:** asking the identical image again shows how often the model changes its answer by chance.
- **Text-only check:** the same facts written as text with no image. Right from text but wrong from the image counts as a *misread*.

| Model | Accuracy | Understanding |
|---|---:|---:|
| Mistral Large 4 | 100% (28 tasks) | 100% |
| Nemotron 3 Nano Omni 30B | 67% | 57% |
| Nemotron 3.5 Super VL 120B | 62% | 43% |
| Qwen3-VL 2B | 48% | 33% |
| SmolVLM 500M | **35%** | **13%** |

**Headline finding:** when one fact changed, SmolVLM gave the *old* answer back 24 times out of 36. It answers from habit, not from the image.

### 4.5 Honesty record

Three flaws we found in our own grading or task design are reported, not hidden. Each fix has tests and a rescoring note saved on the affected runs. The README's "Results at a glance" section lists them.

---

## 5. Feature tour: every page of the website

The frontend is a Next.js app; every page reads from the FastAPI backend through `/api/*`.

| Page (route) | What it does | Key files |
|---|---|---|
| **Workspace** (`/`) | Hero "Can AI read the route?" with a live network diagram. Four variant buttons (Original, Rearranged, Essential link down, Backup available). **Reveal proof** overlays the verified route. **Change image family** swaps in a verified task from another family, with family-specific **redraw buttons** (Gain halved, Transposed, Flood moved and so on), each re-verified live. Stats strip, pipeline strip, findings card, recent experiments, and a 5-step **Workspace tour** on first visit. | `src/app/page.tsx`, `BenchmarkHero.tsx`, `WorkspaceTour.tsx`, `StatsStrip.tsx`, `PipelineStrip.tsx`, `FindingsCard.tsx` |
| **Create experiment** (`/experiments/new`) | Pick a family with a searchable picker, a question type, difficulty, count and seed. **Preview first task**, then **Generate tasks**, which saves the batch and opens it. Also: **Financial charts → Use my data** (type or paste rows, or import Excel columns) and **Upload images** (human confirms each answer). | `CreateExperimentForm.tsx`, `FamilyPicker.tsx`, `SalesForm.tsx`, `WorkbookImport.tsx`, `ImageImport.tsx` |
| **Describe a scene** (`/experiments/new/scene`) | Type a description and one **Cloudflare FLUX.1 schnell** request draws it. A human then draws an oval around the subject, writes the question and answer, and confirms. Only human-verified scenes can be evaluated. | `DescribeSceneForm.tsx`, `DescribedSceneDetails.tsx`, `SceneProof.tsx`, `backend/described_scenes.py` |
| **Task library** (`/tasks`) | Every saved task, filterable by family, question type, difficulty and status. Reveal the key and proof per task. | `TaskLibraryView.tsx` |
| **Experiment detail** (`/experiments/{id}`) | Task images, question, reference answer (collapsible), enlarge or zoom, **Run evaluation** panel, saved runs, scores, **Verify reproducibility**, downloads (offline evidence, results JSON, benchmark) and delete. | `ExperimentDetailView.tsx`, `NetworkComparisonView.tsx`, `BenchmarkBoard.tsx`, `ReproducibilityPanel.tsx`, `EvaluationPanel.tsx` |
| **Run evaluation** (inside experiment) | Model cards: API models are selectable, and local models show as greyed "PC" cards on the hosted demo. Settings: output-token ceiling and answer mode. Shows the planned request count ("16 planned OpenRouter requests using a free model."), then runs, saving and showing progress live. | `EvaluationPanel.tsx`, `VisionModelPicker.tsx`, `HostedRunNote.tsx` |
| **Task review** (`/experiments/{id}/review/{runId}/{taskId}`) | For one model reply: the exact clean input, raw reply, key, grade and request settings. Reached from **Failure analysis**. | `TaskReview.tsx`, `TaskEvidence.tsx` |
| **Investigate** (`/experiments/{id}/investigate`) | Two experiments on a model. **Blind vs. Sighted** sends the real diagram and a same-size *blank* image with identical prompts. If the model does as well blind, it isn't using the image. **Show Me the Route** has the model name a path, and every hop is checked against the real graph, so invented links are caught. Includes **Review request plan**, **Run**, **Resume**, saved investigations and a live progress counter. | `Investigations.tsx`, `backend/investigations.py` |
| **Judge's Challenge** (investigate page, challenge mode) | A game for visitors: pick a family, answer it yourself, then **Reveal proof** to see the verified answer and how the saved models answered. It makes no model requests. | `backend/challenge.py` |
| **Method** (`/method`) | The evidence page: problem, design, every study's scorecard with 95% Wilson intervals, Understanding bars, noise floor, a seeing-or-reasoning table, a heatmap of which redraws break which models, and requirement-by-requirement evidence. | `MethodView.tsx`, `UnderstandingStudy.tsx`, `StudyScorecard.tsx` |
| **Models** (`/models`) | "Where each model runs" (API vs offline), configuration status, last recorded checks, and links to saved sets to evaluate. | `src/app/models/page.tsx` |

Shared UI lives in `src/components/layout/` (shell and theme toggle with dark mode) and `src/components/ui/` (Icon, ImageViewer, Select, StatusBadge). Unless a path is given, the component files above are in `src/components/experiments/`.

---

## 6. Architecture and data flow

```
Browser ──► Next.js 16 (App Router, React 19, Tailwind 4)
              │  /api/* is proxied (next.config.ts rewrite; proxyTimeout 120 s)
              ▼
           FastAPI (backend/main.py → create_app factory, backend/routes.py)
              │
              ├── generation / verification / rendering  (NetworkX, Pillow)
              ├── storage.py → SQLite (ekayantra.sqlite3) + PNG files
              └── evaluation adapters → OpenRouter / NVIDIA Build / Groq / local llama.cpp
                                       Cloudflare Workers AI (FLUX) for scenes only
```

- **The model request is stateless.** The answer key, graph data and proof image never leave the backend.
- **Runs are background jobs.** Evaluations and investigations run as FastAPI background tasks with a 300-second lease that is renewed on each save. The UI polls for progress. A run whose lease expires shows as "interrupted" and can be resumed.
- **Seed data:** `backend/seed/` holds the saved SQLite database and images (143 experiments, about 1,400 images). On first start with an empty data folder, `main.py` copies the seed in (`backend/snapshot.py` builds it). **This seed is the evidence for every published number.**
- **Types** shared by the frontend live in `src/types/ekayantra.ts`. The API client and hooks are in `src/lib/backend.ts` and `src/lib/useBackend.ts`.

### Main API endpoints (all under `/api`)

| Area | Endpoints |
|---|---|
| Health and config | `GET /health`, `GET /models`, `GET /evaluation/options` (includes `hostedDemo: true` on the live site) |
| Experiments | `POST /experiments/preview`, `POST /experiments/generate`, `GET /experiments`, `GET/DELETE /experiments/{id}` |
| Tasks | `GET /tasks`, `GET /tasks/{id}/image` (clean), `/explanation` (proof), `/views` (redraws), `/model-input` |
| Evaluation | `GET/POST /experiments/{id}/evaluations` |
| Investigations | `GET /experiments/{id}/investigations`, `POST .../plan`, `POST .../investigations`, `POST .../{run}/resume`, `GET .../{run}/inputs/{i}` |
| Challenge | `GET /experiments/{id}/challenge` |
| Reproducibility | `GET/POST /experiments/{id}/reproducibility` |
| Exports | `GET /experiments/{id}/export`, `/judge-package`, `/benchmark` |
| Custom inputs | `POST /charts/preview`, `/charts/save`, `/charts/workbook`, `/images/import`, `/scenes/generate`, `PUT /experiments/{id}/scene-review` |
| Studies | `GET /studies/{cross-family, difficulty-sweep, understanding}`, `GET /submission/evidence` |

Interactive docs are at `http://127.0.0.1:8000/docs` when the backend runs locally.

---

## 7. Image families (25 families, 41 question types)

The dispatch table is in `backend/generation.py`.

| Group | Families (`id` → question types) |
|---|---|
| **Core** | `network-diagrams` → reachability, failover-route, disconnecting-link, shortest-route, minimum-cut · `financial-charts` → trend, threshold, comparison, candlestick · `bar-pie-charts` → bar-comparison, bar-difference, pie-share · `table-grids` → cell-lookup, row-aggregate, schedule-free · `flowcharts` → decision-trace, branch-count · `geometry-grids` → grid-path, grid-area, grid-symmetry · `object-scenes` → counting, occlusion, relative-position |
| **Applied** (1 question each) | `river-gauges`, `earthquakes` (seismograms), `lab-reports`, `ecg-strips`, `chest-phantoms`, `cold-chain`, `air-stations`, `flood-maps`, `water-reports`, `inspection`, `electricity`, `solar-thermal`, `access-plans` |
| **Technical sheets** (newer, no saved model scores) | `house-blueprints`, `vehicle-blueprints`, `circuit-schematics`, `cad-drawings`, `inventory-reports` |
| **Custom inputs** | Monthly sales charts from your own data, FLUX-described scenes (human-reviewed), uploaded images (human-confirmed answers) |

The README section "Supported Image Families & Question Types" gives each question in full plus its checker.

Family code: `backend/families/` (`networks.py`, `charts.py`, `bar_pie.py`, `tables.py`, `flowcharts.py`, `grids.py`, `scenes.py`, `applied_visuals.py`, `field_images.py`, `river_gauges.py`, `technical_sheets.py`, `monthly_sales.py`, `network_pixels.py`).

**Adding a family:**
1. Write a generator, two independent solvers and a renderer.
2. Register them in `generation.py`, `verification.py` and `rendering.py`.
3. Add redraws in `views.py` if relevant.
4. Add tests in `backend/tests/test_pipeline.py`. It parametrises over every family, checking generate → verify → render and that clean images carry no answer marks.

---

## 8. Models and providers

| Provider | Model | Role |
|---|---|---|
| OpenRouter (free route) | `nvidia/nemotron-3.5-super-vl:free` | Selectable on the live site |
| NVIDIA Build (trial credits) | `mistralai/mistral-large-4-1t-a52b` (~1T, 52B active) | Strongest model tested; selectable on the live site |
| NVIDIA Build | Nemotron 3.5 Super VL 120B, Nemotron 3 Nano Omni 30B | Used by the study scripts (`backend/cross_family.py`) |
| Groq (free plan) | `qwen/qwen3.8-27b` | Network study only (about 95 image requests a day) |
| Local llama.cpp | `local/Qwen3VL-2B-Instruct-Q4_K_M`, `local/SmolVLM-500M-Instruct-Q8_0` | Offline on the author's PC (`start-local-vision.ps1`, ports 8340/8341); weights are **not** in the repo |
| Cloudflare Workers AI | `@cf/black-forest-labs/flux-1-schnell` | Draws scenes only, never grades |
| Historical pilot | GPT-4o mini, Gemini 2.5 Flash-Lite | 10-task pilot, older provenance |

Models are **only evaluated**. No model ever produces a reference answer.

---

## 9. Running it

### Local development (Windows PowerShell shown; on macOS/Linux use `backend/.venv/bin/python`)

```powershell
# Backend (from the ekayantra folder)
python -m venv backend/.venv
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
backend\.venv\Scripts\python.exe -m uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8000

# Frontend (second terminal)
npm install
npm run dev        # http://localhost:3000, proxies /api to 127.0.0.1:8000 (override with BACKEND_URL)
```

Without any API keys, everything saved still works: studies, runs, proofs, the challenge and redraws. Only *new* model runs need keys.

### Keys (optional)

- Put them in **`backend/.env.local`**; `.env.example` lists the names.
- Variables: `OPENROUTER_API_KEY` / `OPENROUTER_API_KEYS`, `EKAYANTRA_VISION_MODELS`, `EKAYANTRA_FREE_ONLY=1`, `NVIDIA_API_KEY`, `GROQ_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `EKAYANTRA_LOCAL_VISION=1`.
- The live site also sets `EKAYANTRA_HOSTED_DEMO=1`, which shows the "small free server" notes.
- **Never commit or print this file.** Each person uses their own keys.

### Checks

```powershell
backend\.venv\Scripts\python.exe -m pytest -q     # 288 tests
npm run lint
npx tsc --noEmit
npm run build
```

### Docker

`docker compose up --build`, then open http://localhost:3000. The first start seeds a volume from `backend/seed`.

### Useful backend modules (run with `python -m backend.<name>`)

| Module | Purpose |
|---|---|
| `reproducibility <experiment_id>` | Regenerate a benchmark and compare pixels and hashes |
| `cross_family --verify / --plan / --run MODEL / --report` | Cross-family study (`--study difficulty` for the sweep) |
| `understanding --generate / --verify / --plan / --run MODEL / --report` | Understanding study |
| `nvidia_benchmark --run`, `hosted_benchmark` | Hosted network benchmark runners |
| `mutation_check` | Breaks each checker one at a time; tests must catch all 9 mutants |
| `metric_check` | Shows why strict grading is kept (ChartQA/VQA-style leniency accepts nothing extra) |
| `submission_audit` | Requirement audit → `submission/requirement-evidence.json` |
| `judge_package PATH` | Verifies an offline evidence package |
| `snapshot` | Rebuilds `backend/seed` (**careful: this is the evidence**) |

---

## 10. Deployment (live demo)

- **Render**, free plan (0.1 CPU, 512 MB, Singapore). The service root is `deploy/` and it builds `deploy/Dockerfile`.
- That Dockerfile **git-clones the repo** during the build. Docker caches that layer, so **"Deploy latest commit" can silently reuse old code**. Always use **Manual Deploy → Clear build cache & deploy**.
- To confirm a deploy is live, call `GET /api/evaluation/options`. It should include `"hostedDemo": true`.
- The free server **sleeps after 15 minutes idle** (up to a minute to wake). On every restart, data is reseeded from `backend/seed`, so **runs created on the live site are wiped**. Saved runs are the permanent evidence.
- Avoid firing many heavy requests at once (for example many `/views` redraws in parallel); 0.1 CPU will stall and restart.

---

## 11. Rules for anyone (or any agent) changing this project

1. **Never commit secrets.** `backend/.env.local` and `.env.local` stay private. Don't print key values in logs or chat.
2. **Don't touch the evidence.** `backend/seed/`, `benchmarks/*.json` and `submission/*.json|md` back every published number. Don't regenerate or overwrite them unless that is the explicit task.
3. **Reference answers come only from code verifiers**, never from a model. Keep the clean image free of answer marks, and never send proof images, graph data or keys to a model.
4. **Keep the test count at 288** unless the team agrees to change it, because the slides and video quote it. Prefer adding assertions to existing tests.
5. **Grading stays strict:** exact match after light normalisation. Unscorable replies are not wrong answers; they are counted separately.
6. **One request per task, no retries inside a run.** Quota or access errors stop that model.
7. **$0 budget:** only free or trial routes (`EKAYANTRA_FREE_ONLY=1`). Don't run paid models.
8. **Next.js 16 is newer than most training data.** Read `AGENTS.md` and `node_modules/next/dist/docs/` before changing framework-level code (routing, config, caching).
9. **Report results honestly.** Four tasks per cell is a small sample, so findings are screening results, not rankings. Keep limitations visible.
10. **Commits:** conventional format (`feat:`, `fix:`, `docs:` …). Push and redeploy only when the owner agrees; every deploy wipes runs made on the live site.

---

## 12. Glossary

| Term | Meaning here |
|---|---|
| **Task** | One image, one question and one verified reference answer |
| **Experiment** | A saved batch of tasks (plus its model runs) |
| **Run** | One model answering every task in an experiment |
| **Clean image** | What the model sees: no answer marks |
| **Proof / explanation image** | The same image with the answer overlaid, for humans only |
| **Seed** | A string that makes generation repeatable |
| **Frozen manifest** | A JSON in `benchmarks/` fixing questions and image SHA-256 hashes |
| **Holdout** | New topologies frozen before testing, to check a finding repeats |
| **Paired score** | A set passes only if both linked variants are right |
| **Redraw** | The same task re-rendered from changed data; the answer stays or changes by design |
| **Understanding score** | Original and every redraw answered correctly |
| **Noise floor** | How often a model changes its answer on the identical image |
| **Unscorable** | A reply with no gradable bare answer |
| **Blind vs. Sighted** | Same prompt with a blank image vs the real one |
| **Show Me the Route** | The model names a path, and each hop is checked against the graph |
| **Wilson interval** | The 95% confidence range shown on every rate |

---

## 13. Where to read next

1. `README.md`: the three-minute demo, the website control guide, all study details, and the provider sections.
2. `submission/PROBLEM-AND-SOLUTION.md`: the problem and solution in short form.
3. `submission/REQUIREMENTS-AUDIT.md`: each track requirement mapped to evidence.
4. `submission/UNDERSTANDING-FINDINGS.md`, `CROSS-FAMILY-FINDINGS.md`, `DIFFICULTY-SWEEP-FINDINGS.md`: full study write-ups.
5. Code entry points: `backend/main.py` → `backend/routes.py` → `backend/service.py` / `generation.py` / `verification.py` / `evaluation.py`; frontend `src/app/page.tsx` and `src/components/experiments/`.
