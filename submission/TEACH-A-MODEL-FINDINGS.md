# Teach a Model: findings

Model: `HuggingFaceTB/SmolVLM-500M-Instruct`, LoRA fine-tuned on verified factory tasks.
Split fingerprint: `c19aed330ca30294886d47a9da2a3e2a5dec0fdcc4259a7a8d36aec257908b4d` (benchmarks/teach-v1.json, written before training).

**Held-out families: -6.7 points (p = 0.0884). No measured transfer by the pre-registered rule. ChartQA real charts: -3.2 points (harm).**

| Test set | Base | Tuned | Change | McNemar p | Guessing floor |
|---|---|---|---|---|---|
| Seen families, new seeds | 145/401 (36%, 32%–41%) | 253/401 (63%, 58%–68%) | +26.9 pts | 3.75e-20 | 38% |
| Held-out families (never trained on) | 56/180 (31%, 25%–38%) | 44/180 (24%, 19%–31%) | -6.7 pts | 0.0884 | 36% |
| ChartQA real charts (human-written questions) | 93/250 (37%, 31%–43%) | 85/250 (34%, 28%–40%) | -3.2 pts | 0.134 | n/a |

## Held-out families

| Family | Base | Tuned |
|---|---|---|
| air-stations | 10/30 (33%, 19%–51%) | 10/30 (33%, 19%–51%) |
| electricity | 0/30 (0%, 0%–11%) | 0/30 (0%, 0%–11%) |
| flowcharts | 10/30 (33%, 19%–51%) | 10/30 (33%, 19%–51%) |
| solar-thermal | 12/30 (40%, 25%–58%) | 10/30 (33%, 19%–51%) |
| vehicle-blueprints | 13/30 (43%, 27%–61%) | 4/30 (13%, 5%–30%) |
| water-reports | 11/30 (37%, 22%–55%) | 10/30 (33%, 19%–51%) |

## Pre-registered rule

- Success: Tuned is at least 5 percentage points above base on held-out families and McNemar p < 0.05.
- Harm: A drop of more than 2 points on ChartQA counts as harm and is reported as such.
- Otherwise: Any other outcome is reported as no measured transfer, with the same tables.
- Scoring: Unscorable replies count as not correct, as in every other study in this project.

Intervals are 95% Wilson intervals. Unscorable replies count as not correct. The guessing floor is the score of always giving each question type's most common answer.
