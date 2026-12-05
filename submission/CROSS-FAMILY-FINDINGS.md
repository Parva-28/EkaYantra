# Cross-family study (cross-family-v1)

Every generator family and question type, 4 frozen tasks each. Each model received the clean PNG, the question, its assumptions and the answer-format instruction. References come from the generators' independent checkers, not from any model. Cells show correct / graded. Unscorable replies and request errors are excluded from the denominator and listed.

## Totals

| Model | Correct / graded | Accuracy | Unscorable | Request errors | Attempted |
|---|---:|---:|---:|---:|---:|
| `mistralai/mistral-large-4-1t-a52b` | 28/28 | 100% | 0 | 0 | 28 |
| `nvidia/nemotron-3.5-super-vl-120b-a12b` | 87/123 | 71% | 21 | 0 | 144 |
| `qwen/qwen3.8-27b` | 2/4 | 50% | 0 | 0 | 4 |

## By visual skill

| Skill | `mistralai/mistral-large-4-1t-a52b` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `qwen/qwen3.8-27b` |
|---|---:|---:|---:|
| Map reading | 4/4 | 8/8 | — |
| Read charts | 16/16 | 34/38 | — |
| Read tables and documents | — | 16/18 | — |
| Spatial reasoning | 4/4 | 15/31 | — |
| Trace connections | 4/4 | 14/28 | 2/4 |

## By family and question type

| Family | Question | Majority-answer baseline | `mistralai/mistral-large-4-1t-a52b` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `qwen/qwen3.8-27b` |
|---|---|---:|---:|---:|---:|
| access-plans | access-route | 2/4 | 4/4 | 2/4 | 2/4 |
| air-stations | air-highest | 2/4 | 4/4 | 4/4 | — |
| bar-pie-charts | bar-comparison | 3/4 | 4/4 | 4/4 | — |
| bar-pie-charts | bar-difference | 2/4 | 4/4 | 1/1 (3 unscorable) | — |
| bar-pie-charts | pie-share | 3/4 | 4/4 | 4/4 | — |
| chest-phantoms | phantom-region | 2/4 | 4/4 | 3/4 | — |
| cold-chain | cold-duration | 2/4 | 4/4 | 1/4 | — |
| earthquakes | quake-window | 2/4 | — | 4/4 | — |
| ecg-strips | ecg-count | 1/4 | — | 2/3 (1 unscorable) | — |
| electricity | first-overload | 1/4 | — | 3/3 (1 unscorable) | — |
| financial-charts | trend | 2/4 | — | 4/4 | — |
| financial-charts | threshold | 1/4 | — | 0/0 (4 unscorable) | — |
| financial-charts | comparison | 2/4 | — | 4/4 | — |
| financial-charts | candlestick | 3/4 | — | 3/3 (1 unscorable) | — |
| flood-maps | flood-road | 2/4 | — | 4/4 | — |
| flowcharts | decision-trace | 1/4 | — | 2/4 | — |
| flowcharts | branch-count | 1/4 | — | 0/1 (3 unscorable) | — |
| geometry-grids | grid-path | 2/4 | — | 2/4 | — |
| geometry-grids | grid-area | 2/4 | — | 0/0 (4 unscorable) | — |
| geometry-grids | grid-symmetry | 2/4 | — | 1/4 | — |
| inspection | missing-part | 2/4 | — | 4/4 | — |
| lab-reports | lab-range | 2/4 | — | 4/4 | — |
| network-diagrams | reachability | 2/4 | — | 3/4 | — |
| network-diagrams | failover-route | 2/4 | — | 2/4 | — |
| network-diagrams | disconnecting-link | 2/4 | — | 3/4 | — |
| network-diagrams | shortest-route | 1/4 | — | 0/4 | — |
| network-diagrams | minimum-cut | 2/4 | — | 2/3 (1 unscorable) | — |
| object-scenes | counting | 2/4 | — | 2/3 (1 unscorable) | — |
| object-scenes | occlusion | 2/4 | — | 1/4 | — |
| object-scenes | relative-position | 2/4 | — | 1/4 | — |
| river-gauges | water-threshold | 2/4 | — | 4/4 | — |
| solar-thermal | hottest-panel | 2/4 | — | 1/4 | — |
| table-grids | cell-lookup | 1/4 | — | 2/2 (2 unscorable) | — |
| table-grids | row-aggregate | 2/4 | — | 4/4 | — |
| table-grids | schedule-free | 4/4 | — | 4/4 | — |
| water-reports | water-limit | 2/4 | — | 2/4 | — |

Small samples (four tasks per question type) show where to look, not stable rankings. Open a run in the app (experiment → Run details & task review) to see each image, raw reply and proof.
