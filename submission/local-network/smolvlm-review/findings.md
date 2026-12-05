# Controlled Network Benchmark findings

Real local model results

16 frozen diagrams. A pair passes when both answers are correct.

## local/SmolVLM-500M-Instruct-Q8_0 · Local llama.cpp

10/13 correct (16 tasks), 3 incorrect, 3 unscorable, 0 request failures, 0 missing

- Both failed-link variants correct in the same set: 0 passed, 2 scorable, 4 eligible
- All failed links · 2/5 graded correct, 8/8 attempted
- Disconnected (No) · 0/3 graded correct, 4/4 attempted
- Backup survives (Yes) · 2/2 graded correct, 4/4 attempted
- Rearrangement · 4 passed, 4 scorable, 4 eligible
- Essential link failure · 0 passed, 3 scorable, 4 eligible
- Backup route · 2 passed, 2 scorable, 4 eligible

## Inspect an example

Set 1, original.
Can Computer A reach Server B using only active connections?

Verified answer **Yes**. Active route: Computer A → Router 2 → Server B

local/SmolVLM-500M-Instruct-Q8_0 (Local llama.cpp) was graded **correct**.
Raw reply " Yes, Computer A can reach Server B using only active connections."

[Open the clean input and reveal its proof](review.html#8fefc24c5ecc4189920c96c8435cdba1).
