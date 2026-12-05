# Controlled Network Benchmark findings

Real local model results

16 frozen diagrams. A pair passes when both answers are correct.

## local/SmolVLM-500M-Instruct-Q8_0 · Local llama.cpp

12/16 correct (16 tasks), 4 incorrect, 0 unscorable, 0 request failures, 0 missing

Saved question followed by: Answer with one word, Yes or No.

- Both failed-link variants correct in the same set: 0 passed, 4 scorable, 4 eligible
- All failed links · 4/8 graded correct, 8/8 attempted
- Disconnected (No) · 0/4 graded correct, 4/4 attempted
- Backup survives (Yes) · 4/4 graded correct, 4/4 attempted
- Rearrangement · 4 passed, 4 scorable, 4 eligible
- Essential link failure · 0 passed, 4 scorable, 4 eligible
- Backup route · 4 passed, 4 scorable, 4 eligible

## local/Qwen3VL-2B-Instruct-Q4_K_M · Local llama.cpp

13/16 correct (16 tasks), 3 incorrect, 0 unscorable, 0 request failures, 0 missing

Saved question followed by: Answer with one word, Yes or No.

- Both failed-link variants correct in the same set: 2 passed, 4 scorable, 4 eligible
- All failed links · 5/8 graded correct, 8/8 attempted
- Disconnected (No) · 2/4 graded correct, 4/4 attempted
- Backup survives (Yes) · 3/4 graded correct, 4/4 attempted
- Rearrangement · 4 passed, 4 scorable, 4 eligible
- Essential link failure · 2 passed, 4 scorable, 4 eligible
- Backup route · 3 passed, 4 scorable, 4 eligible

## local/Qwen3VL-2B-Instruct-Q4_K_M · Local llama.cpp

0/0 correct (16 tasks), 0 incorrect, 16 unscorable, 0 request failures, 0 missing

Saved question alone

- Both failed-link variants correct in the same set: 0 passed, 0 scorable, 4 eligible
- All failed links · 0/0 graded correct, 8/8 attempted
- Disconnected (No) · 0/0 graded correct, 4/4 attempted
- Backup survives (Yes) · 0/0 graded correct, 4/4 attempted
- Rearrangement · 0 passed, 0 scorable, 4 eligible
- Essential link failure · 0 passed, 0 scorable, 4 eligible
- Backup route · 0 passed, 0 scorable, 4 eligible

## local/SmolVLM-500M-Instruct-Q8_0 · Local llama.cpp

10/13 correct (16 tasks), 3 incorrect, 3 unscorable, 0 request failures, 0 missing

Saved question alone

- Both failed-link variants correct in the same set: 0 passed, 2 scorable, 4 eligible
- All failed links · 2/5 graded correct, 8/8 attempted
- Disconnected (No) · 0/3 graded correct, 4/4 attempted
- Backup survives (Yes) · 2/2 graded correct, 4/4 attempted
- Rearrangement · 4 passed, 4 scorable, 4 eligible
- Essential link failure · 0 passed, 3 scorable, 4 eligible
- Backup route · 2 passed, 2 scorable, 4 eligible

## Inspect an example

Set 1, backup-failure.
Can Computer A reach Server B using only active connections?

Verified answer **Yes**. The failed link connects Router 2 and Server B. Active route: Computer A → Router 2 → Router 5 → Router 6 → Server B

local/Qwen3VL-2B-Instruct-Q4_K_M (Local llama.cpp) was graded **incorrect**.
Raw reply "No"

[Open the clean input and reveal its proof](review.html#7f81df8a4bd443a18ae256ca5a3c7d12).
