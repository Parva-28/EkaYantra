# EkaYantra — submission video (about 3½ minutes)

## What the two sample videos include, and how ours matches

| In the samples | What it looks like there | Our version |
|---|---|---|
| **Motion-graphics hook** (sample 1, whole video) | Big one-line statements, one per beat: the problem, then one feature per card, then a stats row, a tagline and an end card | A 15-second opening and a 15-second close built the same way (scenes A and H) |
| **A product name and a one-line promise up front** | "Say hello to …", then the problem in one line | "Say hello to EkaYantra." + "One red cross. Is the server still reachable?" |
| **One real story, told start to finish** (sample 2) | One repair followed from the customer's report to the case closing | One question followed from generation → proof → redraws → models → understanding → judge |
| **Numbered chapter label, top left** | "1 The customer reports it" … "6 The case is closed" | Chapters 1–6 below |
| **Tech badge, top right, changes every scene** | Names the exact API used in that scene ("Server API: group created, members added") | A badge line for every scene below |
| **Side panel next to the screen** | Who this person is, with three bullets | "What this shows" panel, three bullets, in chapters 2, 4 and 5 |
| **Burned-in subtitles** of the narration | White text on a dark bar, bottom centre | Same; generate with Clipchamp auto-captions, then fix the numbers by hand |
| **Real screen recording, real clicks** | Forms, a map, an Assign button | Workspace buttons, Reveal proof, Method page, Judge's challenge |
| **Narrator voice, first person** | "Here's the problem", "here's my favourite part" | Same tone, see the spoken lines |
| **Stats row** | 4 people · 3 languages · 1 conversation · 0 repeats | 25 families · 1,426 verified images · 3 independent checks · 288 tests · $0 |
| **Tagline + end card** | Tagline, logo, "Built on …" | Tagline, logo, tech stack line, repo link |
| **Ends back on the landing page** | Final line spoken over the home page | Final line spoken over the Workspace |

## Tools (all free)

- **Record:** Windows Snipping Tool (screen record) or OBS Studio, 1920×1080, browser at 100% zoom, full screen (F11).
- **Edit:** Clipchamp (comes with Windows 11). It does the text overlays, the chapter labels, the badge and auto-subtitles.
- **Voice:** record the narration separately with a headset mic, then lay it over the screen recording. That's easier than talking while clicking.
- **Style:** one font throughout. Chapter label = small orange dot + white text, top left. Badge = small dark pill, top right. Subtitles = white on a 70% black bar.

## Before you record

- The backend must be running on port 8000 and the frontend on port 3000. Open http://localhost:3000.
- On the first visit the **Workspace tour** opens: press **Skip tour**.
- Close other tabs, turn on Focus mode (no notifications) and hide the bookmarks bar.
- Dry-run chapter 3 once. **Change image family** is random, so it may take a few presses to reach the seismogram. Record that part as its own clip and cut out the extra presses.
- Record each chapter as a separate clip. A mistake then only costs one chapter.

Spoken lines are in quotes. *Italic lines are what you do on screen.* **Label / Badge / Panel** are overlays you add in the editor.

---

## A · 0:00 – 0:15 · Hook (motion graphics, no screen recording)

Plain dark background, one statement per card, about 3 seconds each:

1. **Say hello to EkaYantra.** *(logo)*
2. **One red cross on a network diagram.** *(show the network image with the red cross)*
3. **Is the server still reachable?**
4. **A wrong Yes hides an outage. A wrong No starts a needless escalation.**
5. **Can AI vision models tell the difference?**

"Say hello to EkaYantra. A red cross on a network diagram means one connection failed. The real question is whether the server is still reachable. Can AI vision models tell the difference? We built a factory to find out."

## 1 · 0:15 – 0:35 · The problem

**Label:** 1 The question
**Badge:** Next.js 16 · React 19 workspace

*The Workspace is open on the network diagram, with **Original** selected.*

"This is the EkaYantra workspace. Every question here is a picture, and every picture comes with an answer that code has proven, not a person has guessed. Here's the problem with today's benchmarks: a model can score well just by saying Yes every time."

## 2 · 0:35 – 1:05 · The factory makes a verified question

**Label:** 2 The factory makes a question
**Badge:** Python · Pillow draws it · NetworkX + BFS prove it
**Panel — What this shows:**
- Drawn by code from a seed
- Same network, four ways
- Answer proven three ways

*Click the four variant buttons in turn: **Original**, **Rearranged**, **Essential link down**, **Backup available**.*

"Code draws every image from a seed, writes the question and computes the answer. Here's one network four ways. The same links rearranged: still Yes. One essential link fails: No. A different link fails but a backup survives: Yes."

*Click **Reveal proof**.*

**Badge changes to:** Pixel verifier: reads the PNG, never the graph

"And here's my favourite part. Every answer is checked three ways: NetworkX, a separate breadth-first search, and a third checker that never sees the graph. It reads the answer back from the pixels alone. All 151 saved network images agree."

## 3 · 1:05 – 1:30 · One factory, 25 kinds of image

**Label:** 3 Any image, redrawn
**Badge:** FastAPI · /tasks/{id}/views · both verifiers re-run

*Click **Change image family** until the seismogram appears.*

"The same factory makes 25 families of images: charts, tables, lab reports, maps, seismograms."

*Click **Gain halved**.*

"It can redraw any task from its data. Halve the gain: every swing is half as tall, and the answer stays the same."

*Click **Shifted 10 s**.*

"Shift the recording ten seconds: the loudest window moves, and the answer key moves with it. Every redraw passes both verifiers again."

## 4 · 1:30 – 1:55 · The models answer

**Label:** 4 The models answer
**Badge:** NVIDIA Build hosted models · llama.cpp local models
**Panel — What this shows:**
- Six hosted families, two local models
- Every reply saved, raw
- Every score links to its image and proof

*Click **See model results** on the Workspace, scroll the score table, and open one task to show the image, the raw reply and the proof.*

"Then we ask the models: hosted ones like Mistral Large 4 and Nemotron, and small local ones like Qwen and SmolVLM, running on a laptop. Every reply is saved as it came back. Every score links to its image, the raw reply and the proof, so nothing is taken on trust."

## 5 · 1:55 – 2:50 · Does a right answer mean it understood?

**Label:** 5 Right answer, or real understanding?
**Badge:** Understanding study · Wilson 95% intervals · SQLite
**Panel — What this shows:**
- 144 frozen tasks, 256 redraws
- Asked twice: the noise floor
- Image vs text: seeing or reasoning

*Open **Method** and scroll to "Does a right answer mean the model understood the image?"*

"Accuracy says a model got an answer right. It doesn't say the model read the image. So we redrew 144 frozen tasks 256 ways. Some redraws keep every fact, some change one fact and so the answer. A task counts as understood only if the model gets the original and every redraw right."

*Point at the SmolVLM bars.*

"SmolVLM is right on 35% of the originals, but understands only 12%. When one fact changed, it gave the old answer back 24 times out of 36. It answers from habit, not from the picture."

*Point at the Mistral bars.*

"Mistral Large 4 kept every task it finished, and all 64 of their redraws."

*Point at the noise-floor line under Nemotron 3.5 Super.*

"We also asked every image twice. Nemotron changes a quarter of its answers on the identical image, so part of its drop is just noise. That noise floor is what each gap has to beat."

*Scroll to the seeing-or-reasoning table, then open **Which redraws break which models**.*

"With the data written as text instead of an image, we can tell whether a model misread the picture or failed to reason. And this heatmap shows exactly which redraws break which models."

## 6 · 2:50 – 3:10 · Your turn

**Label:** 6 Your turn
**Badge:** Judge's challenge · live, in the browser

*Go back to **Workspace**, press **Try the judge's challenge**, pick a family chip, answer one image, then press **Reveal proof**.*

"Judges can play too: pick any family, answer from the clean image, then reveal the verified proof and see how the saved models answered."

## B · 3:10 – 3:30 · Close (motion graphics, then the Workspace)

**Stats row** (one card, numbers counting up):

| 25 | 1,426 | 3 | 288 | $0 |
|---|---|---|---|---|
| image families | verified images | independent checks per answer | tests passing | total cost |

"On the network benchmark, SmolVLM scores 12 out of 16, yet catches none of the 4 real outages, because answering Yes every time already scores 75%. EkaYantra makes that visible."

**Tagline card:** *Every image drawn by code. Every answer proven. Every score traceable.*

**End card:** EkaYantra logo · *Built with Next.js, React, FastAPI, SQLite and Pillow* · github.com/Parva-28/EkaYantra · Parva Chhatrola · Innodata AI Hackathon, Track 2: Visual Task Factory

*Over the Workspace:* "EkaYantra. Every answer proven, every score traceable."

---

## Checklist: nothing left out

- [ ] Problem stated in the first 15 seconds
- [ ] Track named (Track 2, Visual Task Factory) on the end card
- [ ] Features shown live: variants, Reveal proof, Change image family, redraws, model results with raw reply, Understanding study, heatmap, Judge's challenge
- [ ] Tech stack named: a badge in every chapter, plus the end card
- [ ] Verification explained: NetworkX, BFS and the pixel reader
- [ ] Results with numbers: SmolVLM 35% → 12%, Mistral 64/64, the noise floor, 12/16 with 0/4 outages
- [ ] Openness: every score links to its image, raw reply and proof
- [ ] Engineering quality: 288 tests, $0 cost
- [ ] Repo link on screen for at least 3 seconds
- [ ] Subtitles checked: numbers spelled correctly ("SmolVLM", "Nemotron", "NetworkX")

**Numbers used, to check before recording:**
- SmolVLM: 35% → 12% understood; 24 of 36 old answers repeated; 12/16 on the network benchmark with 0/4 outages caught.
- Mistral: 28/28 tasks and 64/64 redraws.
- Nemotron 3.5 Super: noise floor 25%.
- 151/151 network images read back from pixels.
- 25 families · 1,426 verified images · 144 tasks · 256 redraws · 288 tests · $0.
