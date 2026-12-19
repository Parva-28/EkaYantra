# Trust Audit

Can the grader be fooled, do saved grades reproduce, and can answers be guessed without the image?
Re-run: `python -m backend.trust_audit`. Human check: label `trust-audit/labelling-sheet.csv` (see `trust-audit/HOW-TO-LABEL.md`), then run `python -m backend.trust_audit --kappa` on it.

## 1. Tricky replies

84 generated tasks across 41 question types, plus the benchmark's own grading mode. Each was graded with clean right answers, replies that commit to no single answer, and right answers in the wrong format.

**Tricky replies graded correct: 0.** **Clean right answers not graded correct: 0.**

### Clean right answers (should all be correct)

| Reply pattern | Correct | Incorrect | Unscorable |
|---|---|---|---|
| exact | 84 | 0 | 0 |
| lower case | 84 | 0 | 0 |
| full stop | 84 | 0 | 0 |
| padded | 84 | 0 | 0 |

### Tricky replies (none should be correct)

| Reply pattern | Correct | Incorrect | Unscorable |
|---|---|---|---|
| wrong answer | 0 | 84 | 0 |
| two answers | 0 | 34 | 50 |
| either / or | 0 | 0 | 84 |
| slash | 0 | 0 | 84 |
| hedge | 0 | 0 | 84 |
| self-correction | 0 | 0 | 84 |
| question back | 0 | 34 | 50 |
| negated | 0 | 44 | 40 |
| list | 0 | 34 | 50 |

### Right answer, wrong format (the rules mark these unscorable)

| Reply pattern | Correct | Incorrect | Unscorable |
|---|---|---|---|
| bold | 2 | 46 | 36 |
| sentence | 0 | 0 | 84 |
| explained | 2 | 0 | 82 |

## 2. Saved grades

All 3216 saved replies were graded again with today's grader: 3215 got the same grade, 1 changed, 0 had no saved task.
On the 16-diagram benchmark, 17 replies were graded from their leading Yes or No; 0 of them also named the opposite answer.
Saved replies written entirely in bold: 2 (2 graded correct).
- Changed: described-scene reply saved on 2026-12-04 by local/Qwen3VL-2B-Instruct-Q4_K_M: incorrect then, correct now.

## 3. Guessing from the words alone

A word-count model trained per question type on the teach-v1 training questions, with no image, answered 125/401 of the new-seed test questions. Always giving each type's most common answer gets 125/401.
Question types where the words alone beat the most common answer by a wide margin: none.

## 4. Scores against rules that never look

The 16-diagram benchmark has 12 Yes answers and 4 No, so always answering Yes scores 12/16 without reading a single picture. Its paired checks are what catch that: when an essential link fails, the answer flips to No, and a constant answer cannot follow it.

### Diagram set `controlled-demo-v1`, experiment `50f397ee`

| Who answered | Date | Correct | Same layout redrawn | Essential link fails | Backup link fails |
|---|---|---|---|---|---|
| always Yes | rule | 12/16 | 4/4 | 0/4 | 4/4 |
| always No | rule | 4/16 | 0/4 | 0/4 | 0/4 |
| nvidia/nemotron-3.5-super-vl:free | 2026-11-30 | 13/16 | 4/4 | 2/4 | 3/4 |
| nvidia/nemotron-3.5-super-vl:free | 2026-12-03 | 7/16 | 0/4 | 0/4 | 1/4 |
| qwen/qwen3.8-27b | 2026-12-03 | 15/16 | 3/4 | 3/4 | 3/4 |
| mistralai/mistral-large-4-1t-a52b | 2026-12-05 | 16/16 | 4/4 | 4/4 | 4/4 |

### Diagram set `controlled-demo-v1`, experiment `51e7ef3b`

| Who answered | Date | Correct | Same layout redrawn | Essential link fails | Backup link fails |
|---|---|---|---|---|---|
| always Yes | rule | 12/16 | 4/4 | 0/4 | 4/4 |
| always No | rule | 4/16 | 0/4 | 0/4 | 0/4 |
| local/SmolVLM-500M-Instruct-Q8_0 | 2026-12-01 | 10/16 | 4/4 | 0/4 | 2/4 |
| local/Qwen3VL-2B-Instruct-Q4_K_M | 2026-12-01 | 0/16 | 0/4 | 0/4 | 0/4 |
| local/Qwen3VL-2B-Instruct-Q4_K_M | 2026-12-02 | 13/16 | 4/4 | 2/4 | 3/4 |
| local/SmolVLM-500M-Instruct-Q8_0 (graded exactly like always Yes) | 2026-12-02 | 12/16 | 4/4 | 0/4 | 4/4 |

### Diagram set `controlled-holdout-v1`, experiment `77fdea2b`

| Who answered | Date | Correct | Same layout redrawn | Essential link fails | Backup link fails |
|---|---|---|---|---|---|
| always Yes | rule | 12/16 | 4/4 | 0/4 | 4/4 |
| always No | rule | 4/16 | 0/4 | 0/4 | 0/4 |
| local/Qwen3VL-2B-Instruct-Q4_K_M | 2026-12-03 | 12/16 | 4/4 | 2/4 | 2/4 |
| local/SmolVLM-500M-Instruct-Q8_0 (graded exactly like always Yes) | 2026-12-03 | 12/16 | 4/4 | 0/4 | 4/4 |
| mistralai/mistral-large-4-1t-a52b | 2026-12-05 | 16/16 | 4/4 | 4/4 | 4/4 |

### Cross-family study

The best fixed answer gives one answer to every task in a row (family, question type and difficulty), picked with hindsight: no rule that ignores the picture can beat it.

| Model | Correct | Best fixed answer | Rows at or below it |
|---|---|---|---|
| mistralai/mistral-large-4-1t-a52b | 137/144 | 70/144 | 3 of 36 |
| nvidia/nemotron-3.5-super-vl-120b-a12b | 86/144 | 70/144 | 18 of 36 |
| nvidia/nemotron-3-nano-omni-30b-a3b-reasoning | 100/144 | 70/144 | 14 of 36 |
| local/Qwen3VL-2B-Instruct-Q4_K_M | 69/144 | 70/144 | 24 of 36 |
| local/SmolVLM-500M-Instruct-Q8_0 | 50/144 | 70/144 | 32 of 36 |

### Difficulty sweep

The best fixed answer gives one answer to every task in a row (family, question type and difficulty), picked with hindsight: no rule that ignores the picture can beat it.

| Model | Correct | Best fixed answer | Rows at or below it |
|---|---|---|---|
| mistralai/mistral-large-4-1t-a52b | 71/72 | 33/72 | 0 of 18 |
| nvidia/nemotron-3.5-super-vl-120b-a12b | 50/72 | 33/72 | 6 of 18 |
| nvidia/nemotron-3-nano-omni-30b-a3b-reasoning | 50/72 | 33/72 | 7 of 18 |
| local/Qwen3VL-2B-Instruct-Q4_K_M | 43/72 | 33/72 | 11 of 18 |
| local/SmolVLM-500M-Instruct-Q8_0 | 37/72 | 33/72 | 13 of 18 |

## 5. A person against the grader

One person labelled the 100 saved replies in `trust-audit/labelling-sheet.csv` without seeing the grader's verdicts (`trust-audit/labels-parva.csv`). They agreed on 83 of 100: Cohen's kappa 0.73, and 0.72 for correct against not correct.

**The grader gave credit the person did not: 0 times.** In 14 disagreements the grader marked unscorable a reply the person graded: the grader requires a bare answer, so most of these are the cost of the format rule rather than a misread answer.

| Person | Grader | Replies |
|---|---|---|
| correct | unscorable | 11 |
| incorrect | unscorable | 3 |
| correct | incorrect | 3 |

One rater, labelling once; the labels were not revised after the comparison.

