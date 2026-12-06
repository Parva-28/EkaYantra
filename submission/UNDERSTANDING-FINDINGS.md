# Understanding study (understanding-v1)

144 frozen cross-family tasks across 36 question types, each redrawn by its own family renderer: 256 redraws, 170 that keep the facts and 86 that change one visible fact and therefore the answer. Both verifiers check every redraw, and its answer key comes from them, never from a model.

**Understanding** counts a task only when the model answers the original and every redraw of it correctly. **Accuracy** is the usual score on the same originals. The **noise floor** is how often the model's answer changes when the identical image is asked again. **Kept answer** is the share of fact-keeping redraws still answered correctly after a correct original; **followed change** is the same for fact-changing redraws, and **repeated old answer** counts replies that ignored the change.

## Accuracy against understanding

| Model | Tasks scored | Accuracy | Understanding | Kept answer | Followed change | Repeated old answer | Noise floor |
|---|---:|---:|---:|---:|---:|---:|---:|
| `mistralai/mistral-large-4-1t-a52b` | 28 | 100% (28/28; 95% CI 88–100%) | 100% (28/28; 95% CI 88–100%) | 100% (44/44; 95% CI 92–100%) | 100% (20/20; 95% CI 84–100%) | 0% (0/20; 95% CI 0–16%) | n/a |
| `nvidia/nemotron-3.5-super-vl-120b-a12b` | 76 | 62% (47/76; 95% CI 51–72%) | 43% (33/76; 95% CI 33–55%) | 84% (57/68; 95% CI 73–91%) | 82% (28/34; 95% CI 66–92%) | 6% (2/34; 95% CI 2–19%) | 25% (14/57; 95% CI 15–37%) |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | 76 | 67% (51/76; 95% CI 56–77%) | 57% (43/76; 95% CI 45–67%) | 91% (73/80; 95% CI 83–96%) | 92% (34/37; 95% CI 79–97%) | 8% (3/37; 95% CI 3–21%) | 18% (14/76; 95% CI 11–29%) |
| `local/Qwen3VL-2B-Instruct-Q4_K_M` | 144 | 48% (69/144; 95% CI 40–56%) | 33% (48/144; 95% CI 26–41%) | 85% (70/82; 95% CI 76–91%) | 74% (40/54; 95% CI 61–84%) | 24% (13/54; 95% CI 15–37%) | 3% (4/122; 95% CI 1–8%) |
| `local/SmolVLM-500M-Instruct-Q8_0` | 144 | 35% (50/144; 95% CI 27–43%) | 12% (18/144; 95% CI 8–19%) | 80% (48/60; 95% CI 68–88%) | 28% (10/36; 95% CI 16–44%) | 67% (24/36; 95% CI 50–80%) | 0% (0/136; 95% CI 0–3%) |

## Seeing or reasoning

For bar-pie-charts, financial-charts, flowcharts, geometry-grids, lab-reports, network-diagrams, object-scenes, river-gauges, table-grids, the same question was also asked with the image's data written as text and no image. *Misread* means right from the text but wrong from the image: the reasoning was there, the reading was not. *Neither* means wrong both ways.

| Model | Both right | Misread the image | Right only with the image | Wrong both ways |
|---|---:|---:|---:|---:|
| `nvidia/nemotron-3.5-super-vl-120b-a12b` | 39 | 9 | 8 | 5 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | 41 | 5 | 10 | 20 |
| `local/Qwen3VL-2B-Instruct-Q4_K_M` | 25 | 7 | 18 | 31 |
| `local/SmolVLM-500M-Instruct-Q8_0` | 13 | 8 | 20 | 53 |

## Which redraws break which models

Each cell: redraws answered correctly / redraws whose original was answered correctly.

| Family · redraw | Answer | `mistralai/mistral-large-4-1t-a52b` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | `local/Qwen3VL-2B-Instruct-Q4_K_M` | `local/SmolVLM-500M-Instruct-Q8_0` |
|---|---|---:|---:|---:|---:|---:|
| access-plans · Routes swapped | kept | — | — | — | 2/2 | 2/2 |
| air-stations · Stations reordered | changes | — | — | — | 0/2 | 0/2 |
| bar-pie-charts · Axes swapped | kept | 4/4 | 5/5 | 8/8 | 7/8 | 4/5 |
| bar-pie-charts · Largest swapped | changes | 8/8 | 8/8 | 8/8 | 8/8 | 4/7 |
| bar-pie-charts · Reordered | kept | 8/8 | 8/9 | 12/12 | 12/12 | 5/8 |
| bar-pie-charts · Rotated start | kept | 4/4 | 4/4 | 4/4 | 4/4 | 3/3 |
| chest-phantoms · Moved vertically | kept | — | — | — | 4/4 | 2/2 |
| chest-phantoms · Other side | changes | — | — | — | 3/4 | 0/2 |
| cold-chain · Time reversed | kept | — | — | — | 2/2 | 1/4 |
| earthquakes · Gain halved | kept | — | — | — | 3/3 | 1/1 |
| earthquakes · Shifted 10 s | changes | — | — | — | 1/3 | 0/1 |
| electricity · As columns | kept | — | — | — | 0/1 | — |
| financial-charts · As columns | kept | 12/12 | 8/8 | 11/11 | 6/9 | 4/6 |
| financial-charts · OHLC bars | kept | 4/4 | 2/3 | 4/4 | — | — |
| financial-charts · One session flipped | changes | 4/4 | 2/3 | 4/4 | — | — |
| financial-charts · Sessions reordered | kept | 4/4 | 2/3 | 3/4 | — | — |
| financial-charts · Time reversed | changes | 4/4 | 4/4 | 4/4 | 4/4 | 2/4 |
| financial-charts · Values exchanged | changes | 4/4 | 4/4 | 4/4 | 4/4 | 0/2 |
| flood-maps · Flood moved | changes | — | — | — | 0/1 | 0/1 |
| flood-maps · Roads relabelled | changes | — | — | — | 0/1 | 0/1 |
| flowcharts · Right to left | kept | — | — | — | 1/1 | 1/1 |
| geometry-grids · Mirror recoloured | changes | — | 0/1 | 1/2 | 0/1 | 0/2 |
| geometry-grids · One tile removed | changes | — | — | 1/1 | — | — |
| geometry-grids · Reflected | kept | 4/4 | 3/3 | 3/5 | 0/3 | 4/4 |
| geometry-grids · Turned | kept | 4/4 | 3/3 | 2/5 | 0/3 | 4/4 |
| inspection · Sockets reordered | changes | — | — | — | 4/4 | 0/1 |
| lab-reports · New result | changes | — | 3/4 | 2/3 | 0/2 | 0/2 |
| lab-reports · Rows swapped | kept | — | 4/4 | 3/3 | 2/2 | 2/2 |
| network-diagrams · Link switched | changes | — | 2/4 | 2/3 | 1/3 | 0/1 |
| network-diagrams · Rearranged | kept | — | 8/10 | 3/4 | 4/4 | 4/5 |
| object-scenes · Flipped | kept | — | — | — | 2/2 | — |
| object-scenes · Mirrored | kept | — | — | — | 1/2 | — |
| object-scenes · One removed | changes | — | — | — | 2/2 | — |
| river-gauges · In feet | kept | — | — | — | 2/2 | 2/2 |
| river-gauges · Level changed | changes | — | — | — | 0/2 | 0/2 |
| solar-thermal · Panels reordered | kept | — | — | — | 4/4 | 1/2 |
| table-grids · Cells swapped | changes | — | 2/2 | 4/4 | 4/4 | 3/4 |
| table-grids · Columns shuffled | kept | — | 6/8 | 8/8 | 4/4 | 1/1 |
| table-grids · Row values swapped | changes | — | 3/4 | 4/4 | 4/4 | 0/1 |
| table-grids · Rows shuffled | kept | — | 3/6 | 8/8 | 8/8 | 4/5 |
| table-grids · Transposed | kept | — | 1/2 | 4/4 | 4/4 | 3/4 |
| water-reports · Samples reordered | changes | — | — | — | 3/3 | 1/2 |

Small samples: four originals per question type. Intervals are 95% Wilson intervals on the counts shown. Open any redraw experiment in the app to see each image, raw reply and proof.
