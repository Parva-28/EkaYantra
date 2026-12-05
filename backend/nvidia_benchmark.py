"""Evaluate NVIDIA Build's Mistral Large 4 on the frozen network benchmark and its unseen holdout.

    python -m backend.nvidia_benchmark                 # show the plan and any saved result
    python -m backend.nvidia_benchmark --run           # send up to 16 requests per set, zero retries
"""
import argparse

from .hosted_benchmark import run_frozen_hosted
from .nvidia_vision import NvidiaVision, PROVIDER
from .settings import read_settings
from .submission_audit import HOLDOUT, HOSTED

MODEL = "mistralai/mistral-large-4-1t-a52b"
TIMEOUT = 240
SETTINGS = {"maxOutputTokens": 2048, "responseInstruction": "Answer with one word, Yes or No.",
            "requestTimeoutSeconds": TIMEOUT}
TARGETS = {
    "hosted": (HOSTED, "controlled-network-benchmark-v1.json", "nvidia-mistral-dec2026"),
    "holdout": (HOLDOUT, "controlled-network-holdout-v1.json", "nvidia-mistral-holdout-dec2026"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", choices=[*TARGETS, "both"], default="both")
    parser.add_argument("--run", action="store_true", help="Launch using NVIDIA Build trial credits")
    parser.add_argument("--resume", action="store_true", help="Continue only unattempted items after interruption")
    args = parser.parse_args()
    key = read_settings(("NVIDIA_API_KEY",))["NVIDIA_API_KEY"]
    for name in TARGETS if args.set == "both" else (args.set,):
        experiment_id, manifest, study = TARGETS[name]
        print(f"== {name}")
        run_frozen_hosted(model=MODEL, provider=PROVIDER, api=NvidiaVision(MODEL, max_tokens=2048) if key else None,
                          settings=dict(SETTINGS), study=study, credential="NVIDIA_API_KEY", launch=args.run,
                          pause_seconds=2, resume=args.resume, experiment_id=experiment_id,
                          manifest_name=manifest, request_timeout=TIMEOUT)


if __name__ == "__main__":
    main()
