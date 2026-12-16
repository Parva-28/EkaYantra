# Teach a Model: dataset card

Split `teach-v1`, frozen on 2026-12-16. Fingerprint `c19aed330ca30294886d47a9da2a3e2a5dec0fdcc4259a7a8d36aec257908b4d`.

| Split | Tasks | Families | Question types | Guessing floor | Unique images |
|---|---|---|---|---|---|
| Training | 3400 | 19 | 34 | 33% | 3396 |
| Test: trained families, new seeds | 401 | 19 | 34 | 38% | 401 |
| Test: held-out families | 180 | 6 | 7 | 36% | 180 |

## How clean it is

- **Verified:** 3981/3981 tasks; both independent solvers agreed on 3981/3981.
- **Rejected batches while generating:** 0.
- **Leakage:** 7 test tasks were dropped because their data or image also appeared in training. Remaining overlap with training: new-seed tests 0 images / 0 data, held-out tests 0 / 0.
- **Repeats inside training:** 4 repeated images and 3 repeated data among 3400 tasks (chest-phantoms / phantom-region, network-diagrams / disconnecting-link). Kept: the split was frozen before training.
- **Held-out families** (never in training): flowcharts, solar-thermal, air-stations, electricity, water-reports, vehicle-blueprints.
- **Images:** 3981 PNGs, 123.5 MB.

## Training mix

Difficulty: easy 850, medium 1700, hard 850.
Answer formats: Letter 600, Word or label 1300, Number 900, Yes / No 600.

## Answer balance (2 lopsided question types)

A question type is lopsided when its most common answer is at least 20% above an even split of its answers (a two-answer type at 51/49 is balanced).

| Family | Question type | Tasks | Different answers | Most common | Share |
|---|---|---|---|---|---|
| access-plans | access-route | 100 | 2 | No | 50% |
| bar-pie-charts | bar-comparison | 100 | 6 | North | 22% |
| bar-pie-charts | bar-difference | 100 | 13 | 70 | 16% |
| bar-pie-charts | pie-share | 100 | 5 | Compute | 29% |
| cad-drawings | cad-hole | 100 | 3 | A | 42% |
| chest-phantoms | phantom-region | 100 | 2 | A | 50% |
| circuit-schematics | circuit-trace | 100 | 6 | R6 | 21% |
| cold-chain | cold-duration | 100 | 2 | No | 51% |
| earthquakes | quake-window | 100 | 3 | C | 34% |
| ecg-strips | ecg-count | 100 | 4 | 4 | 26% |
| financial-charts | candlestick | 100 | 8 | 4 | 25% |
| financial-charts | comparison | 100 | 2 | Series Beta | 51% |
| financial-charts | threshold | 100 | 9 | 4 | 18% |
| financial-charts | trend | 100 | 2 | Lower | 51% |
| flood-maps | flood-road | 100 | 3 | A | 34% |
| geometry-grids | grid-area | 100 | 20 | 11 | 16% |
| geometry-grids | grid-path | 100 | 2 | No | 51% |
| geometry-grids | grid-symmetry | 100 | 4 | Blue | 28% |
| house-blueprints | plan-width | 100 | 3 | A | 36% |
| inspection | missing-part | 100 | 3 | A | 34% |
| inventory-reports | inventory-shortage | 100 | 95 | WH-651 | 2% |
| lab-reports | lab-range | 100 | 3 | Above | 34% |
| network-diagrams | disconnecting-link | 100 | 10 | Computer A – Router 2 | 25% |
| network-diagrams | failover-route | 100 | 2 | Yes | 51% |
| network-diagrams | minimum-cut | 100 | 3 | 1 | 60% ⚠ |
| network-diagrams | reachability | 100 | 2 | No | 50% |
| network-diagrams | shortest-route | 100 | 83 | 8 ms (Computer A → Router 2 → Server B) | 5% |
| object-scenes | counting | 100 | 6 | 3 | 41% ⚠ |
| object-scenes | occlusion | 100 | 16 | Coral Diamond | 13% |
| object-scenes | relative-position | 100 | 16 | Teal Circle | 9% |
| river-gauges | water-threshold | 100 | 2 | Yes | 50% |
| table-grids | cell-lookup | 100 | 57 | 33 | 5% |
| table-grids | row-aggregate | 100 | 5 | Team A | 30% |
| table-grids | schedule-free | 100 | 3 | 1 | 50% |

## Checkers

- access-plans: Seeded case target + Observation solver
- air-stations: Seeded case target + Observation solver
- bar-pie-charts: Chart spec evaluator + Independent aggregate & margin checker
- cad-drawings: Drawing specification + Diameter callout lookup
- chest-phantoms: Seeded case target + Observation solver
- circuit-schematics: Drawing specification + Pin-to-component trace
- cold-chain: Seeded case target + Observation solver
- earthquakes: Seeded case target + Observation solver
- ecg-strips: Seeded case target + Observation solver
- electricity: Seeded case target + Observation solver
- financial-charts: Chart spec evaluator + Independent margin & value checker
- flood-maps: Seeded case target + Observation solver
- flowcharts: NetworkX / Rule traversal + Independent DFS / predicate checker
- geometry-grids: NetworkX / Grid model + Independent BFS / symmetry checker
- house-blueprints: Drawing specification + Sorted internal dimensions
- inspection: Seeded case target + Observation solver
- inventory-reports: Drawing specification + Stock deficit calculation
- lab-reports: Seeded case target + Observation solver
- network-diagrams: NetworkX solver + Independent BFS / Dijkstra checker
- object-scenes: Spatial geometry engine + Independent z-order & margin checker
- river-gauges: Reading in decimetres + Waterline and threshold in saved PNG
- solar-thermal: Seeded case target + Observation solver
- table-grids: Table index evaluator + Independent row/cell checker
- vehicle-blueprints: Drawing specification + Dimension endpoints
- water-reports: Seeded case target + Observation solver

## Licence and provenance

- Generated by EkaYantra from synthetic data; no real people, places or records.
- No licence file in the repository yet: choose one before sharing the data.
- HuggingFaceM4/ChartQA is used only for testing, under its own licence.

## Limitations

- Synthetic images: each family has one drawing style, so a model can learn the style along with the skill.
- Tests use medium difficulty only; training mixes easy, medium and hard.
- The guessing floor shows how far answer habits alone go; compare every score with it.

Reproduce: `python -m backend.teach --export`, then `python -m backend.teach_card`.
