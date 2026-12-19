# Update for the video and slides: Teach a Model and the Trust Audit

Paste from here when you update the video and the PPT after the evaluation. Every number below is from the committed results
(`submission/teach-results.json`, `submission/trust-audit.json`). Not committed on purpose, like `VIDEO-SCRIPT.md`.

---

## Video: two new chapters

They add about 50 seconds. To stay near 3½ minutes, shorten chapter 3 (show 3 families, not 5) and chapter 5 (drop the
heatmap line).

### 5b · after chapter 5 · Can the grader be trusted? (about 20 seconds)

**Label:** 5b Can the grader be trusted?
**Badge:** Trust Audit · python -m backend.trust_audit
**Panel — What this shows:**
- 0 of 756 tricky replies accepted
- 3,215 of 3,216 saved grades reproduce
- "Always Yes" scores 75%, and gets caught

*Open **Method** and scroll to "Can the grader be trusted?" Point at the four numbers, then at the table.*

"Every score here comes from one grader, so we tried to fool it. Hedges, two answers, 'yes or no': none of 756 tricky replies
got through. We graded every saved reply again, and 3,215 of 3,216 came out the same. And look at this: always saying Yes
scores 12 out of 16 on our benchmark without opening a single image. The paired diagrams catch it: when a link really fails,
the answer flips to No, and a model that only says Yes misses every one."

### 7 · before the close · Teach a Model (about 30 seconds)

**Label:** 7 Can our questions teach a model?
**Badge:** Kaggle T4 · LoRA · pre-registered
**Panel — What this shows:**
- 3,400 verified practice questions
- Rules fixed before training
- Reported whichever way it went

*Open **Teach a Model**. Point at the verdict box, then the three bars, then the "most common reply" column.*

"Finally, are our questions good enough to teach with? We trained a small model, SmolVLM, on 3,400 of them, on a free Kaggle
GPU, with the rules written down before training. On new pictures of the kinds it practised, it went from 36% to 63%. On kinds
it never saw, it didn't improve: it just swapped one fixed guess for another, and this column shows it. So our questions really
teach, but only the topics you give them. We report that, because we said we would."

### Close: updated stats row

| 25 | 1,426 | 0/756 | +27 pts | $0 |
|---|---|---|---|---|
| image families | verified images | tricky replies accepted | after training on our questions | total cost |

---

## Slides: two new slides

### Slide: Can our questions teach a model?

**Title:** Our verified questions teach a model, but only what they cover

**Three numbers (big):**
- **36% → 63%** on new pictures of the kinds it practised
- **31% → 24%** on kinds it never saw: no transfer
- **37% → 34%** on real charts from the internet

**One line under them:** SmolVLM-500M, trained for 95 minutes on a free Kaggle T4 with 3,400 verified questions. Rules and
test split fixed and fingerprinted before training.

**Speaker note:** Like a student: practise topic A and you get better at topic A, not topic B. On the kinds it never saw, the
model gave one fixed answer to most questions before and after training (5 of 6 kinds). On the kinds it practised, fixed
guessing fell from 6 of 19 kinds to 1. Anyone can re-grade the saved replies with one command.

### Slide: Can the grader be trusted?

**Title:** We tried to fool our own grader

**Four numbers:**
- **0 / 756** tricky replies graded correct
- **3,215 / 3,216** saved grades reproduce
- **125 / 401** from the question words alone, the same as guessing: the words give nothing away
- **12 / 16** for "always say Yes", and **0 / 4** real outages caught

**One line under them:** Accuracy alone can be fooled. Our paired diagrams catch a model that only guesses.

**Speaker note:** SmolVLM's benchmark replies are graded exactly like "always Yes". Mistral Large 4 catches all 4 outages,
Qwen 3.8 27B catches 3.

---

## What not to claim

- Not "training made the model better at charts in general". It did not transfer, and real charts dropped 3 points.
- Not "the grader is perfect". Say what was tested: 756 tricky replies, and every saved grade replayed.
- Not a human-agreement number until the 100-reply labelling sheet is done.
