# Cross-family study (cross-family-v1)

Every generator family and question type at medium difficulty. 4 frozen tasks per cell. Each model received the clean PNG, the question, its assumptions and the answer-format instruction. References come from the generators' independent checkers, not from any model. Cells show correct / graded. Unscorable replies and request errors are excluded from the denominator and listed.

## Totals

| Model | Correct / graded | Accuracy | Correct / attempted | Unscorable | Request errors | Attempted |
|---|---:|---:|---:|---:|---:|---:|
| `mistralai/mistral-large-4-1t-a52b` | 137/138 | 99% | 137/144 (95%) | 6 | 0 | 144 |
| `nvidia/nemotron-3.5-super-vl-120b-a12b` | 86/113 | 76% | 86/144 (60%) | 31 | 0 | 144 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | 100/144 | 69% | 100/144 (69%) | 0 | 0 | 144 |
| `local/Qwen3VL-2B-Instruct-Q4_K_M` | 69/124 | 56% | 69/144 (48%) | 20 | 0 | 144 |
| `local/SmolVLM-500M-Instruct-Q8_0` | 50/136 | 37% | 50/144 (35%) | 8 | 0 | 144 |

Always giving the most common answer in each cell would score 70/144 (49%). Correct / attempted counts every reply a model sent, so a model with many unscorable replies (answers buried in reasoning or sentences) is not flattered by the graded-only figure.

## By visual skill

| | `mistralai/mistral-large-4-1t-a52b` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | `local/Qwen3VL-2B-Instruct-Q4_K_M` | `local/SmolVLM-500M-Instruct-Q8_0` |
|---|---:|---:|---:|---:|---:|
| Map reading | 8/8 | 8/8 | 8/8 | 3/8 | 3/8 |
| Read charts | 48/48 | 34/38 | 40/48 | 29/47 | 21/46 |
| Read tables and documents | 20/20 | 16/16 | 19/20 | 13/18 | 9/20 |
| Spatial reasoning | 32/33 | 14/23 | 25/36 | 17/28 | 9/36 |
| Trace connections | 29/29 | 14/28 | 8/32 | 7/23 | 8/26 |

## By question type

| Family | Question | Majority-answer baseline | `mistralai/mistral-large-4-1t-a52b` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | `local/Qwen3VL-2B-Instruct-Q4_K_M` | `local/SmolVLM-500M-Instruct-Q8_0` |
|---|---|---:|---:|---:|---:|---:|---:|
| access-plans | access-route | 2/4 | 4/4 | 2/4 | 2/4 | 2/4 | 2/4 |
| air-stations | air-highest | 2/4 | 4/4 | 4/4 | 4/4 | 2/4 | 2/4 |
| bar-pie-charts | bar-comparison | 3/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| bar-pie-charts | bar-difference | 2/4 | 4/4 | 1/1 (3 unscorable) | 4/4 | 4/4 | 1/4 |
| bar-pie-charts | pie-share | 3/4 | 4/4 | 4/4 | 4/4 | 4/4 | 3/4 |
| chest-phantoms | phantom-region | 2/4 | 4/4 | 3/4 | 4/4 | 4/4 | 2/4 |
| cold-chain | cold-duration | 2/4 | 4/4 | 1/4 | 3/4 | 2/4 | 4/4 |
| earthquakes | quake-window | 2/4 | 4/4 | 4/4 | 3/4 | 3/4 | 1/4 |
| ecg-strips | ecg-count | 1/4 | 4/4 | 2/3 (1 unscorable) | 0/4 | 0/4 | 0/4 |
| electricity | first-overload | 1/4 | 4/4 | 3/3 (1 unscorable) | 4/4 | 1/3 (1 unscorable) | 0/2 (2 unscorable) |
| financial-charts | trend | 2/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| financial-charts | threshold | 1/4 | 4/4 | 0/0 (4 unscorable) | 3/4 | 1/4 | 0/4 |
| financial-charts | comparison | 2/4 | 4/4 | 4/4 | 4/4 | 4/4 | 2/4 |
| financial-charts | candlestick | 3/4 | 4/4 | 3/3 (1 unscorable) | 4/4 | 0/4 | 0/4 |
| flood-maps | flood-road | 2/4 | 4/4 | 4/4 | 4/4 | 1/4 | 1/4 |
| flowcharts | decision-trace | 1/4 | 4/4 | 2/4 | 1/4 | 1/4 | 0/4 |
| flowcharts | branch-count | 1/4 | 2/2 (2 unscorable) | 0/1 (3 unscorable) | 1/4 | 0/1 (3 unscorable) | 1/4 |
| geometry-grids | grid-path | 2/4 | 4/4 | 2/4 | 2/4 | 2/4 | 2/4 |
| geometry-grids | grid-area | 2/4 | 4/4 | 0/0 (4 unscorable) | 1/4 | 0/4 | 0/4 |
| geometry-grids | grid-symmetry | 2/4 | 2/3 (1 unscorable) | 1/4 | 2/4 | 1/4 | 2/4 |
| inspection | missing-part | 2/4 | 4/4 | 4/4 | 4/4 | 4/4 | 1/4 |
| lab-reports | lab-range | 2/4 | 4/4 | 4/4 | 3/4 | 2/4 | 2/4 |
| network-diagrams | reachability | 2/4 | 4/4 | 3/4 | 2/4 | 2/4 | 0/2 (2 unscorable) |
| network-diagrams | failover-route | 2/4 | 4/4 | 2/4 | 1/4 | 2/4 | 2/4 |
| network-diagrams | disconnecting-link | 2/4 | 4/4 | 3/4 | 0/4 | 0/4 | 0/0 (4 unscorable) |
| network-diagrams | shortest-route | 1/4 | 4/4 | 0/4 | 0/4 | 0/0 (4 unscorable) | 1/4 |
| network-diagrams | minimum-cut | 2/4 | 3/3 (1 unscorable) | 2/3 (1 unscorable) | 1/4 | 0/2 (2 unscorable) | 2/4 |
| object-scenes | counting | 2/4 | 4/4 | 2/3 (1 unscorable) | 4/4 | 2/4 | 0/4 |
| object-scenes | occlusion | 2/4 | 4/4 | 0/1 (3 unscorable) | 1/4 | 0/0 (4 unscorable) | 0/4 |
| object-scenes | relative-position | 2/4 | 2/2 (2 unscorable) | 1/2 (2 unscorable) | 3/4 | 0/0 (4 unscorable) | 0/4 |
| river-gauges | water-threshold | 2/4 | 4/4 | 4/4 | 3/4 | 2/4 | 2/4 |
| solar-thermal | hottest-panel | 2/4 | 4/4 | 1/1 (3 unscorable) | 4/4 | 4/4 | 2/4 |
| table-grids | cell-lookup | 1/4 | 4/4 | 2/2 (2 unscorable) | 4/4 | 4/4 | 4/4 |
| table-grids | row-aggregate | 2/4 | 4/4 | 4/4 | 4/4 | 4/4 | 1/4 |
| table-grids | schedule-free | 4/4 | 4/4 | 4/4 | 4/4 | 0/2 (2 unscorable) | 0/4 |
| water-reports | water-limit | 2/4 | 4/4 | 2/2 (2 unscorable) | 4/4 | 3/4 | 2/4 |

Small samples (four tasks per cell) show where to look, not stable rankings. Open a run in the app (experiment → Run details & task review) to see each image, raw reply and proof.

Note: Qwen 3.8 27B on Groq is in the 16-diagram network study but not here: Groq's free plan allows 200,000 tokens a day (about 95 image requests), which cannot cover this study's tasks.
