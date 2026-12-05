# Review this benchmark

Extract the ZIP. Open review.html in a browser and use Reveal proof beneath a
diagram to inspect the answer and route. findings.md summarizes the saved
scores. results.json contains the answer key, verification and raw responses.

From the EkaYantra project folder run the verifier against the original ZIP:

    python -m backend.judge_package PATH_TO_JUDGE_PACKAGE.zip

The verifier runs locally using the project's Python dependencies.
It makes no provider requests.
