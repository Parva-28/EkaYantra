"""Linked reachability variants and their evaluation metrics."""
from copy import deepcopy
import hashlib
import json
import random

from .families.networks import generate_network_graph, independent_bfs, networkx_reference

COMPARISON_MODE = "network-comparison"
COMPARISON_VERSION = "network-comparison-v1"
CONTROLLED_MODE = "controlled-network-benchmark"
CONTROLLED_VERSION = "controlled-network-benchmark-v1"
VARIANTS = ("original", "rearranged", "link-failure")
CONTROLLED_VARIANTS = ("original", "rearranged", "essential-failure", "backup-failure")
GRADED = {"correct", "incorrect"}


def _rearrange(graph):
    rearranged = deepcopy(graph)
    columns = (graph["width"] - 280) // 250 + 1
    rows = (graph["height"] - 360) // 170 + 1
    rearranged["width"] = 280 + (rows - 1) * 250
    rearranged["height"] = 360 + (columns - 1) * 170
    for node in rearranged["nodes"]:
        col = (node["x"] - 140) // 250
        row = (node["y"] - 190) // 170
        node["x"] = 140 + (rows - 1 - row) * 250
        node["y"] = 190 + col * 170
    return rearranged


def _verify_relationship(original, rearranged, failed, link_id):
    def without_positions(spec):
        return {key: value for key, value in spec.items() if key not in ("nodes", "width", "height")}, [
            {key: value for key, value in node.items() if key not in ("x", "y")}
            for node in spec["nodes"]
        ]

    if without_positions(original) != without_positions(rearranged) or original["nodes"] == rearranged["nodes"]:
        raise ValueError("Rearranged variant must only change layout.")
    before = next(edge for edge in original["edges"] if edge["id"] == link_id)
    candidate = deepcopy(original)
    after = next(edge for edge in candidate["edges"] if edge["id"] == link_id)
    after["status"] = "failed"
    if before["status"] != "active" or candidate != failed:
        raise ValueError("Link failure variant must change exactly one active link.")


def generate_comparison(seed, difficulty, count):
    if not 1 <= count <= 8:
        raise ValueError("Generate between 1 and 8 comparison sets.")
    generation_seed = f"{COMPARISON_VERSION}-{seed}"
    phase = hashlib.sha256(generation_seed.encode()).digest()[0] % 2
    seen = set()
    items = []
    for index in range(count):
        critical = index % 2 == 0
        for attempt in range(120):
            original = generate_network_graph(generation_seed, difficulty, "reachability", index * 2 + phase, attempt)
            key = json.dumps(original, sort_keys=True)
            if key in seen:
                continue
            path = networkx_reference(original)["path"]
            chosen = None
            for left, right in zip(path, path[1:]):
                edge = next(edge for edge in original["edges"] if {edge["from"], edge["to"]} == {left, right})
                failed = deepcopy(original)
                next(link for link in failed["edges"] if link["id"] == edge["id"])["status"] = "failed"
                if independent_bfs(failed)["reachable"] == (not critical):
                    chosen = edge["id"], failed
                    break
            if chosen is None:
                continue
            seen.add(key)
            link_id, failed = chosen
            rearranged = _rearrange(original)
            _verify_relationship(original, rearranged, failed, link_id)
            for variant, spec in zip(VARIANTS, (original, rearranged, failed), strict=True):
                metadata = {"setIndex": index, "variant": variant}
                if variant == "link-failure":
                    metadata.update(changedLinkId=link_id, failureType="critical" if critical else "backup")
                items.append((spec, metadata))
            break
        else:
            raise ValueError(f"Could not find a distinct network for comparison set {index + 1}.")
    return items


def check_variant_answer(comparison, evidence):
    expected = comparison.get("failureType") != "critical"
    if evidence["networkx"]["reachable"] != expected or evidence["bfs"]["reachable"] != expected:
        raise ValueError("The comparison variant did not preserve its expected reachability.")


def generate_controlled_benchmark(seed, difficulty, count):
    if not 1 <= count <= 8:
        raise ValueError("Generate between 1 and 8 controlled benchmark sets.")
    items = []
    seen = set()
    for index in range(count):
        set_seed = f"{CONTROLLED_VERSION}:{seed}:{index + 1}"
        rng = random.Random(set_seed)
        for attempt in range(240):
            original = generate_network_graph(set_seed, difficulty, "reachability", index, attempt)
            for edge in original["edges"]:
                edge["status"] = "active"
            topology = (original["source"], original["target"], tuple(edge["id"] for edge in original["edges"]))
            if topology in seen:
                continue
            route = networkx_reference(original)["path"]
            route_pairs = {frozenset((a, b)) for a, b in zip(route, route[1:])}
            candidates = [edge["id"] for edge in original["edges"]
                          if frozenset((edge["from"], edge["to"])) in route_pairs]
            rng.shuffle(candidates)
            failures = {}
            for link_id in candidates:
                failed = deepcopy(original)
                next(link for link in failed["edges"] if link["id"] == link_id)["status"] = "failed"
                survives = independent_bfs(failed)["reachable"]
                failures.setdefault(survives, (link_id, failed))
                if len(failures) == 2:
                    break
            if len(failures) != 2:
                continue
            rearranged = _rearrange(original)
            essential_id, essential = failures[False]
            backup_id, backup = failures[True]
            _verify_relationship(original, rearranged, essential, essential_id)
            _verify_relationship(original, rearranged, backup, backup_id)
            seen.add(topology)
            variants = (
                (original, {}), (rearranged, {}),
                (essential, {"changedLinkId": essential_id, "failureType": "critical"}),
                (backup, {"changedLinkId": backup_id, "failureType": "backup"}),
            )
            for variant, (spec, metadata) in zip(CONTROLLED_VARIANTS, variants, strict=True):
                items.append((spec, dict(metadata, setIndex=index, variant=variant, setSeed=set_seed)))
            break
        else:
            raise ValueError(f"Could not find a distinct controlled network for set {index + 1}.")
    return items


def input_fingerprint(experiment, tasks):
    """The ordered model inputs, without task IDs so regeneration is comparable."""
    inputs = {
        "configuration": experiment["configuration"],
        "generatorVersion": experiment["generatorVersion"],
        "tasks": [
            {
                "setSeed": task["comparison"]["setSeed"],
                "variant": task["comparison"]["variant"],
                "question": task["question"],
                "imageSha256": task["imageSha256"],
            }
            for task in tasks
        ],
    }
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def _failure_pair(sets, by_task):
    """Score each set's two failed-link diagrams together, so one repeated answer can never pass."""
    outcomes = [[by_task.get(variants[v]["id"], {}).get("status") for v in ("essential-failure", "backup-failure")]
                for variants in sets.values()]
    scored = [pair for pair in outcomes if all(status in GRADED for status in pair)]
    return {"eligible": len(outcomes), "scored": len(scored),
            "passed": sum(pair == ["correct", "correct"] for pair in scored),
            "singleCorrect": sum(pair.count("correct") for pair in scored)}


def run_metrics(tasks, results):
    by_task = {result["taskId"]: result for result in results}
    statuses = [by_task.get(task["id"], {}).get("status") for task in tasks]
    accuracy = {
        "eligible": len(tasks),
        "graded": sum(status in GRADED for status in statuses),
        "correct": statuses.count("correct"),
        "incorrect": statuses.count("incorrect"),
        "unscorable": statuses.count("unscorable"),
        "failed": statuses.count("error"),
        "missing": statuses.count(None),
    }
    costs = [result["usage"]["cost"] for result in results if "cost" in result.get("usage", {})]
    accuracy["reportedCost"] = sum(costs) if costs else None
    accuracy["costReportedFor"] = len(costs)
    sets = {}
    for task in tasks:
        comparison = task.get("comparison")
        if comparison:
            sets.setdefault(comparison["setIndex"], {})[comparison["variant"]] = task

    pairs = {key: {"eligible": 0, "scored": 0, "passed": 0}
             for key in ("layout", "criticalFailure", "backupRoute")}
    for variants in sets.values():
        original = variants["original"]
        comparisons = [("layout", variants["rearranged"])]
        if failed := variants.get("link-failure"):
            key = "criticalFailure" if failed["comparison"]["failureType"] == "critical" else "backupRoute"
            comparisons.append((key, failed))
        else:
            comparisons.extend((
                ("criticalFailure", variants["essential-failure"]),
                ("backupRoute", variants["backup-failure"]),
            ))
        for key, changed in comparisons:
            counts = pairs[key]
            counts["eligible"] += 1
            left, right = (by_task.get(task["id"], {}).get("status") for task in (original, changed))
            if left in GRADED and right in GRADED:
                counts["scored"] += 1
                counts["passed"] += left == right == "correct"
    metrics = {"accuracy": accuracy, "pairs": pairs}
    failures = [task for task in tasks if task.get("comparison", {}).get("variant")
                in ("essential-failure", "backup-failure")]
    if failures:
        def counts(group):
            outcomes = [by_task.get(task["id"], {}).get("status") for task in group]
            return {"eligible": len(group), "attempted": len(group) - outcomes.count(None),
                    "graded": sum(status in GRADED for status in outcomes), "correct": outcomes.count("correct")}

        metrics["failedLinks"] = {
            "all": counts(failures),
            "essential": counts([t for t in failures if t["comparison"]["variant"] == "essential-failure"]),
            "backup": counts([t for t in failures if t["comparison"]["variant"] == "backup-failure"]),
        }
        metrics["failurePair"] = _failure_pair(sets, by_task)
    return metrics



def hosted_pair_metrics(tasks, runs):
    """Compare saved Groq/Qwen and OpenRouter/Nemotron replies on identical graded inputs."""
    qwen = next((r for r in runs if r.get("study") == "groq-qwen-dec2026"), None)
    nemotron = next((r for r in runs if r.get("study") == "frontier-comparison-dec2026"
                     and r["model"] == "nvidia/nemotron-3.5-super-vl:free"), None)
    if not qwen or not nemotron or qwen.get("inputFingerprint") != nemotron.get("inputFingerprint"):
        return None

    qwen_rows = {row["taskId"]: row for row in qwen["results"]}
    nemotron_rows = {row["taskId"]: row for row in nemotron["results"]}
    matched, excluded = [], []
    for task in tasks:
        left = qwen_rows.get(task["id"], {})
        right = nemotron_rows.get(task["id"], {})
        row = {
            "taskId": task["id"],
            "setIndex": task["comparison"]["setIndex"],
            "variant": task["comparison"]["variant"],
            "qwenStatus": left.get("status", "missing"),
            "nemotronStatus": right.get("status", "missing"),
        }
        if row["qwenStatus"] not in GRADED or row["nemotronStatus"] not in GRADED:
            excluded.append(dict(row, reason="Missing gradable reply"))
        elif (
            not left.get("modelInputPrompt")
            or left["modelInputPrompt"] != right.get("modelInputPrompt")
            or not task.get("imageSha256")
            or left.get("imageSha256") != task["imageSha256"]
            or right.get("imageSha256") != task["imageSha256"]
        ):
            excluded.append(dict(row, reason="Image hash or prompt could not be matched"))
        else:
            matched.append(row)

    def counts(eligible, rows):
        return {
            "eligible": eligible,
            "paired": len(rows),
            "qwenCorrect": sum(row["qwenStatus"] == "correct" for row in rows),
            "nemotronCorrect": sum(row["nemotronStatus"] == "correct" for row in rows),
        }

    failed_links = {}
    for key, variants in (
        ("all", ("essential-failure", "backup-failure")),
        ("essential", ("essential-failure",)),
        ("backup", ("backup-failure",)),
    ):
        failed_links[key] = counts(
            sum(task["comparison"]["variant"] in variants for task in tasks),
            [row for row in matched if row["variant"] in variants],
        )
    return {
        **counts(len(tasks), matched),
        "qwenRunId": qwen["id"], "nemotronRunId": nemotron["id"],
        "failedLinks": failed_links, "excluded": excluded,
    }
