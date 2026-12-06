"""Mutation testing: deliberately break the answer checkers and confirm the test suite notices.

Each mutant swaps one exact snippet of source for a broken version, runs pytest, and then restores
the file byte for byte. A mutant is "killed" when at least one test fails; a "survived" mutant means
the tests could not tell the broken code from the real one.

Usage (from the repository root):
    python -m backend.mutation_check            # every mutant, full suite, stop each run at the first failure
    python -m backend.mutation_check --list     # show the catalogue only

Writes submission/mutation-results.json.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "submission" / "mutation-results.json"

# (id, file, original snippet, broken snippet, what the break means)
MUTANTS = [
    ("primary-solver-flipped", "backend/families/networks.py",
     "answer = nx.has_path(network, source, target)",
     "answer = not nx.has_path(network, source, target)",
     "The NetworkX reference answers reachability backwards."),
    ("bfs-uses-failed-links", "backend/families/networks.py",
     'if edge["status"] == "active" and edge.get("id") not in skip_edge_ids:',
     'if edge.get("id") not in skip_edge_ids:',
     "The independent BFS treats failed links as usable."),
    ("agreement-always-true", "backend/families/networks.py",
     'return reference["reachable"] == checker["reachable"]',
     "return True",
     "The two network solvers are reported as agreeing even when they do not."),
    ("dijkstra-ignores-latency", "backend/families/networks.py",
     "heapq.heappush(pq, (cost + w, path + [nxt]))",
     "heapq.heappush(pq, (cost + 1, path + [nxt]))",
     "The independent shortest-route checker counts hops instead of latency."),
    ("pixel-reader-counts-down-links", "backend/families/network_pixels.py",
     '        if state == "active":\n            neighbours[a].append(b)',
     '        if state:\n            neighbours[a].append(b)',
     "The pixel-only reader follows links drawn as failed."),
    ("bar-pie-agreement-skipped", "backend/families/bar_pie.py",
     'agreed = bool(independent["marginOk"] and primary["answerText"] == independent["answerText"])',
     "agreed = True",
     "Bar and pie charts skip the second checker and the margin check."),
    ("grader-accepts-anything", "backend/evaluation.py",
     "    if answer == expected:\n        return \"correct\", answer, []",
     "    if answer is not None:\n        return \"correct\", answer, []",
     "Any parsable model reply is graded correct."),
    ("yes-no-not-strict", "backend/evaluation.py",
     'return value if value in ("yes", "no") else None',
     "return value",
     "Yes/No questions accept any reply as an answer instead of marking it unscorable."),
    ("reproducibility-always-same", "backend/reproducibility.py",
     'return a.size == b.size and a.convert("RGBA").tobytes() == b.convert("RGBA").tobytes()',
     "return True",
     "The reproducibility check says two different pictures are identical."),
]


def _apply(path: Path, original: str, broken: str) -> bytes:
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    if "\r\n" in text:  # match the file's own line endings
        original, broken = original.replace("\n", "\r\n"), broken.replace("\n", "\r\n")
    if text.count(original) != 1:
        raise SystemExit(f"{path}: the snippet to mutate must occur exactly once (found {text.count(original)}).")
    path.write_bytes(text.replace(original, broken).encode("utf-8"))
    return raw


def run_mutant(mutant, python=sys.executable):
    mid, rel, original, broken, meaning = mutant
    path = ROOT / rel
    saved = _apply(path, original, broken)
    started = time.perf_counter()
    try:
        proc = subprocess.run([python, "-m", "pytest", "-q", "-x"], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    finally:
        path.write_bytes(saved)
    if hashlib.sha256(path.read_bytes()).digest() != hashlib.sha256(saved).digest():
        raise SystemExit(f"{rel} was not restored; check it with git diff.")
    tail = [line for line in proc.stdout.splitlines() if line.startswith("FAILED") or " passed" in line or " failed" in line]
    return {
        "id": mid, "file": rel, "meaning": meaning,
        "status": "killed" if proc.returncode != 0 else "survived",
        "caughtBy": next((line.removeprefix("FAILED ").split(" - ")[0] for line in tail if line.startswith("FAILED")), None),
        "summary": tail[-1] if tail else (proc.stdout.strip().splitlines() or [""])[-1],
        "seconds": round(time.perf_counter() - started, 1),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--list", action="store_true", help="print the mutants and exit")
    args = parser.parse_args()
    if args.list:
        for mid, rel, *_rest, meaning in MUTANTS:
            print(f"{mid:34} {rel:40} {meaning}")
        return 0
    results = []
    for mutant in MUTANTS:
        result = run_mutant(mutant)
        print(f"{result['status']:9} {result['id']:34} {result['seconds']:>6}s  {result['caughtBy'] or ''}", flush=True)
        results.append(result)
    killed = sum(r["status"] == "killed" for r in results)
    report = {"generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "killed": killed, "total": len(results), "mutants": results}
    RESULTS.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{killed}/{len(results)} mutants killed; wrote {RESULTS.relative_to(ROOT).as_posix()}")
    return 0 if killed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
