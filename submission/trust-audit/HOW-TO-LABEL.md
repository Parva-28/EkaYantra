# How to label the Trust Audit sheet

`labelling-sheet.csv` has 100 saved model replies. The model's name and the grader's verdict are hidden in
`labelling-key.json`: do not open it until you have finished.

For each row, read the question, the answer key and the reply, then write one word in the last column:

- **correct**: the reply commits to the answer key and to nothing else.
- **incorrect**: the reply commits to a different answer.
- **unscorable**: the reply gives no single answer (it hedges, gives two answers, or never answers).

Judge by meaning, not format: a reply that explains its reasoning and ends on the right answer is **correct** here,
even though the grader requires a bare answer. Comparing the two shows what the format rule costs.

When done, save the file as CSV. In Excel: File > Save As > **CSV UTF-8 (Comma delimited)**, keeping the same name.
Then run, from the `ekayantra` folder:

    python -m backend.trust_audit --kappa submission/trust-audit/labelling-sheet.csv

It prints how often you and the grader agree, Cohen's kappa, and every item where you disagree.
