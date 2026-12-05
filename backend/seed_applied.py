"""Populate the local demo through the same HTTP endpoints used by Create experiment."""
import argparse
import json
import time
from urllib.request import Request, urlopen

from .families.applied_visuals import CATALOG, version_for


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8332)
    parser.add_argument("--evaluate-local", action="store_true")
    parser.add_argument("--families", nargs="+", choices=CATALOG)
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}/api"

    def api(path, payload=None, key=None):
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Idempotency-Key"] = key
        req = Request(base + path, data=json.dumps(payload).encode() if payload else None, headers=headers)
        with urlopen(req, timeout=90) as response:
            return json.load(response)

    experiments = []
    for family, (name, kind, _) in CATALOG.items():
        if args.families and family not in args.families:
            continue
        seed = f"{version_for(kind)}-{family}"
        record = api("/experiments/generate", dict(family=family, name=name + " samples",
                     questionType=kind, seed=seed, difficulty="medium", taskCount=3), seed)
        experiments.append((family, record["id"]))
        print(f"{family}: /experiments/{record['id']}", flush=True)

    if args.evaluate_local:
        model = api("/evaluation/options").get("localModel")
        if not model or not model.startswith("local/"):
            raise SystemExit("Start the local vision server before evaluating.")
        for family, eid in experiments:
            path = f"/experiments/{eid}/evaluations"
            run = api(path, {"model": model}, f"{version_for(CATALOG[family][1])}:{family}:{model}")
            while run["status"] in ("running", "queued"):
                time.sleep(2)
                run = next(r for r in api(path) if r["id"] == run["id"])
            print(f"{family}: {model} {run['status']} {run['summary']}", flush=True)


if __name__ == "__main__":
    main()
