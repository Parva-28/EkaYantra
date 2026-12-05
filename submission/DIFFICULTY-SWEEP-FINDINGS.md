# Difficulty sweep (difficulty-sweep-v1)

Six question types at easy, medium and hard difficulty. Harder means more structure (nodes, cells, objects, rows) or a smaller visual margin (gauge and lab readings close to the threshold). 4 frozen tasks per cell. Each model received the clean PNG, the question, its assumptions and the answer-format instruction. References come from the generators' independent checkers, not from any model. Cells show correct / graded. Unscorable replies and request errors are excluded from the denominator and listed.

## Totals

| Model | Correct / graded | Accuracy | Correct / attempted | Unscorable | Request errors | Attempted |
|---|---:|---:|---:|---:|---:|---:|
| `mistralai/mistral-large-4-1t-a52b` | 71/71 | 100% | 71/72 (99%) | 1 | 0 | 72 |
| `nvidia/nemotron-3.5-super-vl-120b-a12b` | 50/66 | 76% | 50/72 (69%) | 6 | 0 | 72 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | 50/72 | 69% | 50/72 (69%) | 0 | 0 | 72 |
| `local/Qwen3VL-2B-Instruct-Q4_K_M` | 43/72 | 60% | 43/72 (60%) | 0 | 0 | 72 |
| `local/SmolVLM-500M-Instruct-Q8_0` | 37/72 | 51% | 37/72 (51%) | 0 | 0 | 72 |

Always giving the most common answer in each cell would score 33/72 (46%). Correct / attempted counts every reply a model sent, so a model with many unscorable replies (answers buried in reasoning or sentences) is not flattered by the graded-only figure.

## By difficulty

| | `mistralai/mistral-large-4-1t-a52b` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | `local/Qwen3VL-2B-Instruct-Q4_K_M` | `local/SmolVLM-500M-Instruct-Q8_0` |
|---|---:|---:|---:|---:|---:|
| Easy | 24/24 | 19/22 | 19/24 | 14/24 | 11/24 |
| Medium | 24/24 | 16/22 | 19/24 | 16/24 | 10/24 |
| Hard | 23/23 | 15/22 | 12/24 | 13/24 | 16/24 |

## By question type

| Family | Question | Difficulty | Majority-answer baseline | `mistralai/mistral-large-4-1t-a52b` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | `local/Qwen3VL-2B-Instruct-Q4_K_M` | `local/SmolVLM-500M-Instruct-Q8_0` |
|---|---|---|---:|---:|---:|---:|---:|---:|
| network-diagrams | reachability | easy | 2/4 | 4/4 | 2/4 | 3/4 | 1/4 | 2/4 |
| network-diagrams | reachability | medium | 2/4 | 4/4 | 4/4 | 3/4 | 3/4 | 2/4 |
| network-diagrams | reachability | hard | 2/4 | 4/4 | 1/4 | 1/4 | 2/4 | 2/4 |
| geometry-grids | grid-path | easy | 2/4 | 4/4 | 4/4 | 1/4 | 2/4 | 2/4 |
| geometry-grids | grid-path | medium | 2/4 | 4/4 | 1/4 | 2/4 | 3/4 | 2/4 |
| geometry-grids | grid-path | hard | 2/4 | 4/4 | 4/4 | 1/4 | 3/4 | 2/4 |
| object-scenes | counting | easy | 2/4 | 4/4 | 2/3 (1 unscorable) | 4/4 | 3/4 | 1/4 |
| object-scenes | counting | medium | 2/4 | 4/4 | 1/3 (1 unscorable) | 3/4 | 2/4 | 1/4 |
| object-scenes | counting | hard | 2/4 | 4/4 | 0/2 (2 unscorable) | 2/4 | 1/4 | 3/4 |
| table-grids | cell-lookup | easy | 1/4 | 4/4 | 3/3 (1 unscorable) | 4/4 | 4/4 | 2/4 |
| table-grids | cell-lookup | medium | 1/4 | 4/4 | 3/3 (1 unscorable) | 4/4 | 4/4 | 2/4 |
| table-grids | cell-lookup | hard | 1/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| river-gauges | water-threshold | easy | 2/4 | 4/4 | 4/4 | 4/4 | 2/4 | 2/4 |
| river-gauges | water-threshold | medium | 2/4 | 4/4 | 3/4 | 4/4 | 2/4 | 1/4 |
| river-gauges | water-threshold | hard | 2/4 | 3/3 (1 unscorable) | 3/4 | 2/4 | 2/4 | 4/4 |
| lab-reports | lab-range | easy | 2/4 | 4/4 | 4/4 | 3/4 | 2/4 | 2/4 |
| lab-reports | lab-range | medium | 2/4 | 4/4 | 4/4 | 3/4 | 2/4 | 2/4 |
| lab-reports | lab-range | hard | 2/4 | 4/4 | 3/4 | 2/4 | 1/4 | 1/4 |

Small samples (four tasks per cell) show where to look, not stable rankings. Open a run in the app (experiment → Run details & task review) to see each image, raw reply and proof.

Note: Qwen 3.8 27B on Groq is in the 16-diagram network study but not here: Groq's free plan allows 200,000 tokens a day (about 95 image requests), which cannot cover this study's tasks.
