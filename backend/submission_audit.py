"""Read-only checks of the hackathon's primary network evidence."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .benchmark import fingerprint
from .comparison import hosted_pair_metrics, input_fingerprint, run_metrics
from .evaluation import score_answer
from .families.networks import independent_bfs, networkx_reference, check_network_question_png, render_network_question, check_network_layout
from .families import network_pixels
from .families.network_pixels import check_against_graph
from .service import generate_experiment
from .storage import Store
from .investigations import runs as investigations

PRIMARY = "51e7ef3b6f794556bcbd29f3dd992375"
PILOT = "ed03e8677bd74beaa97d424e461fe8c8"
HOSTED = "50f397ee07034b9b922d8d6743ef76b2"
HOLDOUT = "77fdea2b348b42c9b31a7096d053da79"
EVIDENCE_EXPERIMENTS = (PRIMARY, HOLDOUT, HOSTED, PILOT)
HOSTED_STUDIES = ("frontier-comparison-dec2026", "groq-qwen-dec2026",
                  "nvidia-mistral-dec2026", "nvidia-mistral-holdout-dec2026")


def inspect(store):
    checks=[]
    experiments=[]
    for eid in EVIDENCE_EXPERIMENTS:
        experiment=store.experiment(eid)
        if not experiment:
            checks.append(dict(requirement="Saved experiment",status="missing",detail=eid))
            continue
        tasks=store.tasks(eid)
        errors=[]
        for task in tasks:
            graph=task["diagram"]
            nx=networkx_reference(graph)["answerText"]
            bfs="Yes" if independent_bfs(graph)["reachable"] else "No"
            if nx!=bfs or nx!=task["referenceAnswer"]:
                errors.append("Reference disagreement "+task["id"])
            path=store.images/(task["id"]+".png")
            if sha256(path.read_bytes()).hexdigest()!=task["imageSha256"]:
                errors.append("Clean input hash mismatch "+task["id"])
            errors.extend(check_network_question_png(graph,path))
            errors.extend(check_against_graph(graph,path))
            with TemporaryDirectory() as tmp:
                regenerated=Path(tmp)/"clean.png"
                render_network_question(graph,regenerated)
                if regenerated.read_bytes()!=path.read_bytes():
                    errors.append("Clean render differs from saved graph "+task["id"])
            if not check_network_layout(graph)["passed"]:
                errors.append("Graph layout failed "+task["id"])
        if experiment.get("inputFingerprint") and input_fingerprint(experiment,tasks)!=experiment["inputFingerprint"]:
            errors.append("Frozen manifest differs")
        if eid in (PRIMARY,HOLDOUT,HOSTED):
            manifest_name = "controlled-network-holdout-v1.json" if eid==HOLDOUT else "controlled-network-benchmark-v1.json"
            manifest_path = Path(__file__).resolve().parents[1] / "benchmarks" / manifest_name
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if fingerprint(dict(experiment=experiment,tasks=tasks))!=manifest["fingerprint"]:
                errors.append("Frozen inputs differ from the checked-in manifest.")
        if eid in (PRIMARY,HOLDOUT):
            with TemporaryDirectory() as tmp:
                scratch=Store(Path(tmp))
                regenerated=generate_experiment(scratch,experiment["configuration"],"audit-regenerate")
                hashes=[t["imageSha256"] for t in scratch.tasks(regenerated["id"])]
                if hashes!=[t["imageSha256"] for t in tasks]:
                    errors.append("Seed/configuration did not reproduce the saved images")
        summaries=[]
        by_id={t["id"]:t for t in tasks}
        for run in store.evaluations(eid):
            if "mock" in run["provider"].lower():
                continue
            for result in run["results"]:
                task = by_id[result["taskId"]]
                if result.get("imageSha256") and result["imageSha256"]!=task["imageSha256"]:
                    errors.append("Recorded model image hash differs from the verified input.")
                if run.get("study") in HOSTED_STUDIES:
                    instruction = run["requestSettings"]["responseInstruction"]
                    if result.get("modelInputPrompt") != task["question"]+"\n\n"+instruction:
                        errors.append("Hosted comparison prompt cannot be verified.")
                    if run["provider"]!="Google AI Studio" and result.get("providerModel") and result["providerModel"] != run["model"]:
                        errors.append("Hosted reply identifies a different model.")
                    # Groq's free plan and NVIDIA Build trial credits are zero-price; OpenRouter must pin free routes.
                    zero_price = run["provider"] in ("Groq","NVIDIA Build") or run["requestSettings"].get("freeOnly")
                    if not zero_price or (result.get("usage") or {}).get("cost",0) > 0:
                        errors.append("Hosted comparison exceeded its zero-price protocol.")
                if result["status"] in ("correct","incorrect"):
                    status,_,_=score_answer(by_id[result["taskId"]],result["rawResponse"])
                    if status!=result["status"]:
                        errors.append("Saved grade cannot be reproduced")
            metrics=run_metrics(tasks,run["results"])
            summaries.append(dict(model=run["model"],provider=run["provider"],runId=run["id"],status=run["status"],
                summary=run["summary"],study=run.get("study"),settings=run.get("requestSettings"),
                requestError=next((r.get("error") for r in run["results"] if r["status"]=="error"),None),
                attempted=len(run["results"]),eligible=len(tasks),metrics=metrics,
                inputProvenance="Frozen input hashes recorded per response" if all(r.get("imageSha256") for r in run["results"]) else "Legacy pilot associates replies with task IDs. Per-response image hashes were not recorded."))
        experiments.append(dict(id=eid,name=experiment["name"],tasks=len(tasks),verified=not errors,errors=errors,runs=summaries))
        checks.append(dict(requirement="Input images, repeatability, independent answers and saved grades",status="passed" if not errors else "failed",detail=eid))
    from . import cross_family  # cross_family -> groq_vision -> hosted_benchmark imports this module
    studies = {}
    for study in cross_family.STUDIES.values():
        if not study.manifest_path.is_file():
            continue
        body = cross_family.build_report(store, study)
        studies[study.slug] = dict(study=study.name, totals=body["totals"])
        errors = []
        for entry in cross_family.manifest(study)["combinations"]:
            tasks = store.tasks(entry["experimentId"])
            if [t["imageSha256"] for t in tasks] != entry["imageSha256"]:
                errors.append(f"Frozen inputs differ: {entry['family']}/{entry['questionType']}")
            for task in tasks:
                if sha256((store.images/(task["id"]+".png")).read_bytes()).hexdigest() != task["imageSha256"]:
                    errors.append("Clean input hash mismatch "+task["id"])
        if body["gradeMismatches"]:
            errors.append(f"{body['gradeMismatches']} saved grades changed on rescoring")
        checks.append(dict(requirement=f"{study.title}: frozen inputs and reproducible grades",
                           status="passed" if not errors else "failed", detail="; ".join(errors) or study.name))
    pixels = network_pixels.audit(store)
    checks.append(dict(requirement="Network answers read back from the rendered pixels alone",
                       status="passed" if pixels["checked"] and not pixels["failures"] else "failed",
                       detail=f"{pixels['agreed']}/{pixels['checked']} saved reachability and failover images"))
    from . import understanding
    if understanding.MANIFEST.is_file():
        errors = []
        for entry in understanding.manifest()["combinations"]:
            saved = {t["id"]: t for t in store.tasks(entry["redrawExperimentId"])}
            for row in entry["redraws"]:
                task = saved.get(row["taskId"])
                if not task or task["imageSha256"] != row["imageSha256"] or task["referenceAnswer"] != row["answer"]:
                    errors.append(f"Redraw differs from the manifest: {entry['family']}/{row['view']}")
                elif sha256((store.images/(task["id"]+".png")).read_bytes()).hexdigest() != task["imageSha256"]:
                    errors.append("Redraw input hash mismatch "+task["id"])
        checks.append(dict(requirement="Understanding study: saved redraws match their frozen manifest",
                           status="passed" if not errors else "failed", detail="; ".join(errors[:5]) or understanding.STUDY))
    route_evidence = []
    for run in investigations(store,PRIMARY):
        if run["kind"]!="route" or not run["model"].startswith("local/"):
            continue
        results = [item for item in run["items"] if item.get("result")]
        yes = [item for item in results if item["result"].get("verdict")=="Yes" and item["result"]["status"]=="correct"]
        invalid = next((item for item in yes if item["result"].get("invalidHop")),None)
        route_evidence.append(dict(
            runId=run["id"],model=run["model"],attempted=len(results),eligible=len(run["items"]),
            correct=sum(item["result"]["status"]=="correct" for item in results),
            valid=sum(item["result"].get("routeStatus")=="valid" for item in yes),correctYes=len(yes),
            example=dict(taskId=invalid["taskId"],explanation=invalid["result"]["explanation"]) if invalid else None,
        ))
    return dict(primary=PRIMARY,pilot=PILOT,holdout=HOLDOUT,hosted=HOSTED,routeEvidence=route_evidence,
        pixelReadback=dict(checked=pixels["checked"],agreed=pixels["agreed"]),
        studies=studies,hostedPair=hosted_pair_metrics(store.tasks(HOSTED),store.evaluations(HOSTED)),experiments=experiments,checks=checks,
        frontierStatus="The organizers publish no list of accepted models, so acceptance as frontier is their decision. Mistral Large 4 (about 1T parameters) scored 16/16 on the frozen benchmark and its holdout, and several other hosted and local models are saved. Closed frontier models were not run because their APIs need paid access.",
        weights={"Working Implementation":25,"Accuracy & Validation":25,"Meaningful Variation":20,"Originality & Engineering":15,"Practical Impact & Clarity":15})


def main():
    store=Store(Path(__file__).with_name("data"))
    report=inspect(store)
    path=Path("submission/requirement-evidence.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(path)
    for exp in report["experiments"]:
        print(exp["id"],exp["tasks"],"verified" if exp["verified"] else exp["errors"])
    if any(c["status"]!="passed" for c in report["checks"]):
        raise SystemExit(1)


if __name__=="__main__":
    main()
