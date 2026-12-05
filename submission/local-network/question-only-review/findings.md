# Controlled Network Benchmark findings

Real local model results

16 frozen diagrams. A pair passes when both answers are correct.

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

Set 1, original.
Can Computer A reach Server B using only active connections?

Verified answer **Yes**. Active route: Computer A → Router 2 → Server B

local/Qwen3VL-2B-Instruct-Q4_K_M (Local llama.cpp) was graded **unscorable**.
Raw reply "To determine if Computer A can reach Server B using only active connections, let's analyze the provided network diagram.\n\n### Step 1: Understand the Network Topology\n\n- The diagram shows an undirected network with the following components:\n  - **Computers**: Computer A, Router 4, Router 7, Router 8, Router 9\n  - **Routers**: Router 2, Router 5, Router 6, Router 8, Router 9\n  - **Server**: Server B\n\n- The **legend** indicates that a **solid line** represents an **active** connection.\n\n### Step 2"

[Open the clean input and reveal its proof](review.html#8fefc24c5ecc4189920c96c8435cdba1).
