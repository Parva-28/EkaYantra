"""Generate or verify a frozen benchmark through the existing experiment API."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import Request, urlopen

DEFAULT_MANIFEST = Path(__file__).resolve().parents[1] / "benchmarks" / "network-comparison-v1.json"


def fingerprint(detail):
    experiment = detail["experiment"]
    result = {
        "generatorVersion": experiment["generatorVersion"],
        "tasks": [
            {"setIndex": task["comparison"]["setIndex"], "variant": task["comparison"]["variant"],
             "question": task["question"], "imageSha256": task["imageSha256"]}
            for task in detail["tasks"]
        ],
    }
    if "inputFingerprint" in experiment:
        result["inputFingerprint"] = experiment["inputFingerprint"]
        for row, task in zip(result["tasks"], detail["tasks"], strict=True):
            row["setSeed"] = task["comparison"]["setSeed"]
    return result


def verify(base_url, manifest, experiment_id=None):
    def fetch(path, **kwargs):
        with urlopen(Request(base_url.rstrip("/") + "/api" + path, **kwargs), timeout=120) as response:
            return json.load(response)

    if experiment_id is None:
        body = json.dumps(manifest["configuration"], sort_keys=True).encode("utf-8")
        request_key = "frozen-benchmark-" + sha256(body).hexdigest()
        created = fetch("/experiments/generate", data=body,
                        headers={"Content-Type": "application/json", "Idempotency-Key": request_key})
        experiment_id = created["id"]
    detail = fetch(f"/experiments/{experiment_id}")
    if detail["experiment"]["configuration"] != manifest["configuration"]:
        raise ValueError("Experiment settings do not match the frozen benchmark.")
    observed = fingerprint(detail)
    if observed != manifest["fingerprint"]:
        raise ValueError("Generator version, task order, questions, or clean PNG hashes differ from the frozen benchmark.")
    for task in detail["tasks"]:
        with urlopen(base_url.rstrip("/") + task["questionImage"], timeout=15) as response:
            if sha256(response.read()).hexdigest() != task["imageSha256"]:
                raise ValueError(f"Saved PNG does not match its recorded hash for task {task['id']}.")
    return experiment_id, len(observed["tasks"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:3000", help="Frontend or FastAPI base URL")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--experiment-id", help="Verify an existing experiment instead of generating it")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    experiment_id, count = verify(args.base_url, manifest, args.experiment_id)
    print(f"Verified {count} frozen tasks. Experiment ID: {experiment_id}")


if __name__ == "__main__":
    main()

