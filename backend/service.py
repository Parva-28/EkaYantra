"""Atomic batch generation with durable idempotency and explicit rollback."""
from datetime import datetime, timezone
import hashlib
import json
import os
import shutil
from uuid import uuid4

from .comparison import (
    COMPARISON_MODE, COMPARISON_VERSION, CONTROLLED_MODE, CONTROLLED_VERSION,
    check_variant_answer, generate_comparison, generate_controlled_benchmark, input_fingerprint,
)
from .families import applied_visuals, river_gauges, technical_sheets
from .families.network_pixels import check_against_graph
from .families.networks import check_network_question_png, misconception_answers
from .families import monthly_sales
from .generation import generate_batch, get_task_metadata
from .rendering import check_layout, render_explanation, render_question
from .verification import verify_saved_graph
from .views import REDRAW_MODE, redraw_entries, redraw_question


class RequestConflict(ValueError):
    pass


TITLE_PREFIXES = {
    **{family: title for family, (title, _) in technical_sheets.CATALOG.items()},
    **{family: meta[0] for family, meta in applied_visuals.CATALOG.items()},
    "river-gauges": "River gauge",
    "network-diagrams": "Generated network",
    "financial-charts": "Generated chart",
    "object-scenes": "Generated scene",
    "bar-pie-charts": "Generated chart",
    "table-grids": "Generated table",
    "flowcharts": "Generated flowchart",
    "geometry-grids": "Generated grid",
}


def _build_explanation(family: str, question_type: str, spec: dict, evidence: dict) -> tuple[str, str, bool | None]:
    if family in applied_visuals.CATALOG or family in technical_sheets.CATALOG:
        return evidence["primaryAnswer"], evidence["explanation"], None
    if family == "river-gauges":
        return evidence["primaryAnswer"], evidence["explanation"], evidence["primaryAnswer"] == "Yes"
    if family == "network-diagrams":
        labels = {n["id"]: n["label"] for n in spec["nodes"]}
        if question_type in ("reachability", "failover-route"):
            answer = evidence["networkx"]["reachable"]
            text = (
                "Active route: " + " → ".join(labels[n] for n in evidence["networkx"]["path"])
                if answer
                else "The independent BFS reaches only: "
                + ", ".join(labels[n] for n in evidence["bfs"]["visited"])
                + ". Server B is outside this component; no active route exists."
            )
            return ("Yes" if answer else "No", text, answer)
        if question_type == "disconnecting-link":
            ans = evidence["networkx"]["answerText"]
            return (
                ans,
                f"Removing {ans} separates the topology so Computer A can no longer reach Server B; every other active link has a bypass.",
                None,
            )
        if question_type == "shortest-route":
            ans = evidence["networkx"]["answerText"]
            route = evidence["networkx"]["path"]
            hops = " → ".join(labels[n] for n in route)
            return (
                ans,
                f"Summing active link latencies gives {evidence['networkx']['latencyMs']} ms along {hops}, strictly lower than all alternative routes.",
                None,
            )
        if question_type == "minimum-cut":
            cut = evidence["networkx"]
            edges = [
                f"{labels[edge['from']]} → {labels[edge['to']]}"
                for edge in spec["edges"] if edge["id"] in cut["cutEdgeIds"]
            ]
            text = f"One minimum cut removes {', '.join(edges)}. Removing fewer links leaves an active route."
            return cut["answerText"], text, None

    if family == "financial-charts":
        ans = evidence["primaryAnswer"]
        p = evidence["primary"]
        if question_type == "trend":
            return (ans, f"The series starts at {p['start']} and ends at {p['end']} (net change {p['delta']:+d}).", None)
        if question_type == "threshold":
            return (ans, f"{ans} period(s) sit strictly above the {spec['threshold']} dashed target line.", None)
        if question_type == "comparison":
            return (ans, f"Series Alpha peaked at {p['alphaPeak']} while Series Beta peaked at {p['betaPeak']}.", None)
        if question_type == "candlestick":
            return (ans, f"{ans} session(s) closed strictly above their opening price (teal bullish bodies).", None)

    if family == "object-scenes":
        ans = evidence["primaryAnswer"]
        if question_type == "counting":
            return (ans, f"There are {ans} {spec['targetColor'].lower()} {spec['targetShape']}(s) highlighted in green.", None)
        if question_type == "occlusion":
            return (ans, f"{ans} sits on the highest overlapping z-layer with no other object covering it.", None)
        if question_type == "relative-position":
            return (ans, f"{ans} is farthest to the {spec['direction']} by at least {evidence['primary']['marginPx']} px.", None)

    if family == "bar-pie-charts":
        ans = evidence["primaryAnswer"]
        p = evidence["primary"]
        if question_type == "bar-comparison":
            return (ans, f"{ans} has the tallest bar at {p['value']}.", None)
        if question_type == "bar-difference":
            return (ans, f"Highest bar is {p['maxVal']} and lowest bar is {p['minVal']}, giving a difference of {ans}.", None)
        if question_type == "pie-share":
            return (ans, f"{ans} occupies the largest wedge at {p['share']}% of the total.", None)

    if family == "table-grids":
        ans = evidence["primaryAnswer"]
        if question_type == "cell-lookup":
            return (ans, f"Row '{spec['rowHeaders'][spec['targetRow']]}' under '{spec['colHeaders'][spec['targetCol']]}' contains {ans}.", None)
        if question_type == "row-aggregate":
            idx = evidence["primary"]["winnerRow"]
            return (ans, f"Row '{ans}' sums to {evidence['primary']['totals'][idx]}, higher than every other row.", None)
        if question_type == "schedule-free":
            return (ans, f"{ans} time slot(s) display 'Open' across every room simultaneously.", None)

    if family == "flowcharts":
        ans = evidence["primaryAnswer"]
        if question_type == "decision-trace":
            return (ans, f"Evaluating Score={spec['inputs']['score']} and Verified={spec['inputs']['verified']} routes along {' → '.join(evidence['primary']['path'])}.", None)
        if question_type == "branch-count":
            return (ans, f"There are {ans} distinct directed paths from Start to Approved.", None)

    if family == "geometry-grids":
        ans = evidence["primaryAnswer"]
        if question_type == "grid-path":
            ok = evidence["primary"]["reachable"]
            return (ans, "A valid 4-directional path connects S to G." if ok else "Blocked walls separate S from G.", ok)
        if question_type == "grid-area":
            return (ans, f"Counting the 4-connected blue tiles yields {ans} unit squares.", None)
        if question_type == "grid-symmetry":
            return (ans, f"Mirroring across the vertical dashed line requires {ans} at '?'.", None)

    raise ValueError(f"Unsupported combination: {family}/{question_type}")


def generate_experiment(store, configuration: dict, request_key: str):
    serialized = json.dumps(configuration, sort_keys=True)
    request_hash = hashlib.sha256(serialized.encode()).hexdigest()
    moved = []
    stage = None
    family = configuration["family"]
    question_type = configuration["questionType"]

    try:
        with store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT request_hash, record FROM experiments WHERE request_key=?", (request_key,)).fetchone()
            if existing:
                if existing["request_hash"] != request_hash:
                    raise RequestConflict("This submission key was already used with different settings. Start a new submission.")
                return json.loads(existing["record"])
            experiment_id = uuid4().hex
            tasks = []
            stage = store.staging / f"batch-{experiment_id}"
            stage.mkdir(parents=True, exist_ok=True)
            is_comparison = configuration.get("mode") == COMPARISON_MODE
            is_controlled = configuration.get("mode") == CONTROLLED_MODE
            seed, difficulty, count = (configuration[key] for key in ("seed", "difficulty", "taskCount"))
            custom = configuration.get("mode") == "monthly-sales"
            redraw = configuration.get("mode") == REDRAW_MODE
            links = []
            if custom:
                entries = [(monthly_sales.build_spec(configuration), None)]
            elif redraw:
                # Redraws of saved tasks, each re-verified; the answer key comes from the verifiers, not the original.
                built = redraw_entries(store.tasks(configuration["sourceExperimentId"]))
                if not built:
                    raise ValueError("The source experiment has no verified redraws.")
                entries = [(spec, None) for spec, _ in built]
                links = [link for _, link in built]
            elif is_controlled:
                entries = generate_controlled_benchmark(seed, difficulty, count)
            elif is_comparison:
                entries = generate_comparison(seed, difficulty, count)
            else:
                entries = [(spec, None) for spec in generate_batch(
                    seed, difficulty, count, family=family, question_type=question_type,
                )]
            title_prefix = TITLE_PREFIXES[family]
            batch_version = None

            for index, (spec, comparison) in enumerate(entries):
                task_id = uuid4().hex
                spec_path = stage / f"{task_id}.json"
                spec_path.write_text(json.dumps(spec, sort_keys=True), encoding="utf-8")
                evidence = verify_saved_graph(spec_path)
                if comparison:
                    check_variant_answer(comparison, evidence)
                spec = json.loads(spec_path.read_text(encoding="utf-8"))
                layout = check_layout(spec)
                if not layout["passed"]:
                    raise ValueError(f"Task {index+1} failed layout checks: {layout['errors']}")
                clean_path, explanation_path = stage / f"{task_id}.png", stage / f"{task_id}.explanation.png"
                render_question(spec, clean_path)
                if family == "river-gauges":
                    river_gauges.verify_png(clean_path, evidence, spec)
                    layout["constraints"].append("Saved waterline and threshold match station readings")
                if family == "network-diagrams":
                    # The third check never sees the graph: it reads devices, links and the answer from the pixels.
                    raster_errors = check_network_question_png(spec, clean_path) + check_against_graph(spec, clean_path)
                    if raster_errors:
                        raise ValueError(f"Task {index+1} failed question PNG checks: {raster_errors}")
                    layout["constraints"].append("rendered labels, links, and direction markers")
                proof_spec = spec
                if comparison and "changedLinkId" in comparison:
                    link_id = comparison["changedLinkId"]
                    proof_spec = dict(spec, edges=[
                        dict(edge, markedFailed=True) if edge["id"] == link_id else edge
                        for edge in spec["edges"]
                    ])
                render_explanation(proof_spec, evidence, explanation_path)

                meta = (dict(generatorVersion=monthly_sales.VERSION, question=monthly_sales.QUESTIONS[question_type],
                             assumptions="Read the monthly observations from left to right.") if custom
                        else get_task_metadata(family, question_type, spec))
                if redraw:
                    meta = dict(meta, question=redraw_question(spec, meta["question"]))
                if is_controlled:
                    batch_version = CONTROLLED_VERSION
                else:
                    batch_version = COMPARISON_VERSION if comparison else meta["generatorVersion"]
                if custom:
                    ref_answer, explanation, bool_answer = evidence["primaryAnswer"], evidence["primary"]["calculation"], None
                else:
                    ref_answer, explanation, bool_answer = _build_explanation(family, question_type, spec, evidence)
                misconceptions = misconception_answers(spec) if family == "network-diagrams" else []
                if comparison and "changedLinkId" in comparison:
                    changed_link = next(edge for edge in spec["edges"] if edge["id"] == comparison["changedLinkId"])
                    labels = {node["id"]: node["label"] for node in spec["nodes"]}
                    explanation = f"The failed link connects {labels[changed_link['from']]} and {labels[changed_link['to']]}. {explanation}"
                    if comparison["failureType"] == "backup":
                        misconceptions.append({"label": "Assuming the failed link blocks every route", "answer": "No"})

                tasks.append(
                    dict(
                        id=task_id,
                        experimentId=experiment_id,
                        title=spec["title"] if custom else f"{title_prefix} {index+1}",
                        family=family,
                        questionType=question_type,
                        difficulty=configuration["difficulty"],
                        seed=configuration["seed"],
                        taskIndex=index,
                        generatorVersion=batch_version,
                        configuration=configuration,
                        verificationStatus="verified",
                        question=meta["question"],
                        assumptions=meta["assumptions"],
                        referenceAnswer=ref_answer,
                        answer=bool_answer if bool_answer is not None else ref_answer,
                        explanation=explanation,
                        diagram=spec,
                        answerVerification=evidence,
                        layoutValidation=layout,
                        misconceptionAnswers=misconceptions,
                        questionImage=f"/api/tasks/{task_id}/image",
                        explanationImage=f"/api/tasks/{task_id}/explanation",
                        modelInputImage=f"/api/tasks/{task_id}/image",
                        imageSha256=hashlib.sha256(clean_path.read_bytes()).hexdigest(),
                    )
                )
                if custom:
                    tasks[-1]["source"] = "User-provided data"
                if links:
                    link = links[index]
                    tasks[-1]["redraw"] = dict(link, sameAnswer=str(ref_answer).casefold() == link["originalAnswer"].casefold())
                    tasks[-1]["title"] = f"{title_prefix} redraw {index + 1} · {link['label']}"
                if comparison:
                    tasks[-1]["comparison"] = comparison

            record = dict(
                configuration,
                id=experiment_id,
                taskCount=len(tasks),
                requestedTaskCount=len(entries),
                origin="generated",
                verificationStatus="verified",
                evaluationStatus="not-evaluated",
                createdAt=datetime.now(timezone.utc).isoformat(),
                taskIds=[t["id"] for t in tasks],
                generatorVersion=batch_version,
                configuration=configuration,
            )
            if is_comparison or is_controlled:
                record["comparisonSetCount"] = count
            if is_controlled:
                record["inputFingerprint"] = input_fingerprint(record, tasks)
            db.execute("INSERT INTO experiments VALUES (?, ?, ?, ?)", (experiment_id, request_key, request_hash, json.dumps(record)))
            for task in tasks:
                db.execute("INSERT INTO tasks VALUES (?, ?, ?)", (task["id"], experiment_id, json.dumps(task)))
                for suffix in (".png", ".explanation.png"):
                    destination = store.images / (task["id"] + suffix)
                    temp_destination = store.images / f".tmp-{task['id']}{suffix}"
                    shutil.copyfile(stage / destination.name, temp_destination)
                    os.replace(temp_destination, destination)
                    moved.append(destination)
            return record
    except BaseException as error:
        for path in moved:
            path.unlink(missing_ok=True)
        if not isinstance(error, RequestConflict):
            with store.connect() as db:
                db.execute("INSERT INTO rejections(configuration,evidence) VALUES (?,?)", (serialized, json.dumps(getattr(error, "evidence", {"error": str(error)}))))
        raise
    finally:
        if stage is not None:
            shutil.rmtree(stage, ignore_errors=True)
