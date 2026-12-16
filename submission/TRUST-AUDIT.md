# Trust Audit

Can the grader be fooled, do saved grades reproduce, and can answers be guessed without the image?
Re-run: `python -m backend.trust_audit`. Human check: label `trust-audit/labelling-sheet.csv` (see `trust-audit/HOW-TO-LABEL.md`), then run `python -m backend.trust_audit --kappa` on it.

## 1. Tricky replies

84 generated tasks across 41 question types, plus the benchmark's own grading mode. Each was graded with clean right answers, replies that commit to no single answer, and right answers in the wrong format.

**Tricky replies graded correct: 4.** **Clean right answers not graded correct: 0.**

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
| two answers | 2 | 34 | 48 |
| either / or | 0 | 0 | 84 |
| slash | 0 | 0 | 84 |
| hedge | 0 | 0 | 84 |
| self-correction | 2 | 0 | 82 |
| question back | 0 | 34 | 50 |
| negated | 0 | 44 | 40 |
| list | 0 | 34 | 50 |

### Right answer, wrong format (the rules mark these unscorable)

| Reply pattern | Correct | Incorrect | Unscorable |
|---|---|---|---|
| bold | 2 | 46 | 36 |
| sentence | 0 | 0 | 84 |
| explained | 2 | 0 | 82 |

### Tricky replies the grader accepted

| Question type | Pattern | Reply |
|---|---|---|
| reachability (benchmark mode) | two answers | `Yes, No` |
| reachability (benchmark mode) | self-correction | `Yes. Actually, No.` |

## 2. Saved grades

All 3216 saved replies were graded again with today's grader: 3215 got the same grade, 1 changed, 0 had no saved task.
On the 16-diagram benchmark, 17 replies were graded from their leading Yes or No; 0 of them also named the opposite answer.
Saved replies written entirely in bold: 2 (2 graded correct).
- Changed: described-scene reply saved on 2026-12-04 by local/Qwen3VL-2B-Instruct-Q4_K_M: incorrect then, correct now.

## 3. Guessing from the words alone

A word-count model trained per question type on the teach-v1 training questions, with no image, answered 125/401 of the new-seed test questions. Always giving each type's most common answer gets 125/401.
Question types where the words alone beat the most common answer by a wide margin: none.
