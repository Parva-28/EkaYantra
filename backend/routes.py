"""HTTP API. Only explicitly selected clean PNGs are exposed as model input."""
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
import logging
import re
import sqlite3
from typing import Literal
from zipfile import ZipFile

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .comparison import COMPARISON_MODE, CONTROLLED_MODE, input_fingerprint, run_metrics
from .described_scenes import (
    REVIEW_REQUIRED,
    CloudflareScenes,
    SCENE_MODEL,
    SceneError,
    generate_described_scene,
    review_described_scene,
    scene_proof,
)
from .evaluation import (
    OpenRouter,
    LocalVision,
    new_evaluation,
    read_question_png,
    run_evaluation,
)
from .generation import FAMILY_QUESTION_TYPES
from .nvidia_vision import MODEL as NVIDIA_MODEL, PROVIDER as NVIDIA_PROVIDER, MAX_TOKENS as NVIDIA_MAX_TOKENS, NvidiaVision
from .judge_package import make_judge_package, write_benchmark_inputs
from .settings import read_settings
from .storage import Store
from .families import monthly_sales
from .service import RequestConflict, generate_experiment
from .views import task_views


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=3, max_length=80)
    family: Literal[
        "network-diagrams",
        "financial-charts",
        "object-scenes",
        "bar-pie-charts",
        "table-grids",
        "flowcharts",
        "earthquakes",
        "lab-reports",
        "ecg-strips",
        "chest-phantoms",
        "cold-chain",
        "air-stations",
        "flood-maps",
        "water-reports",
        "inspection",
        "electricity",
        "solar-thermal",
        "access-plans",
        "river-gauges",
        "house-blueprints",
        "vehicle-blueprints",
        "circuit-schematics",
        "cad-drawings",
        "inventory-reports",
        "geometry-grids",
    ] = "network-diagrams"
    questionType: Literal[
        "reachability",
        "failover-route",
        "disconnecting-link",
        "shortest-route",
        "minimum-cut",
        "trend",
        "threshold",
        "comparison",
        "candlestick",
        "counting",
        "occlusion",
        "relative-position",
        "bar-comparison",
        "bar-difference",
        "pie-share",
        "cell-lookup",
        "row-aggregate",
        "schedule-free",
        "decision-trace",
        "branch-count",
        "grid-path",
        "quake-window",
        "lab-range",
        "ecg-count",
        "phantom-region",
        "cold-duration",
        "air-highest",
        "flood-road",
        "water-limit",
        "missing-part",
        "first-overload",
        "hottest-panel",
        "access-route",
        "water-threshold",
        "plan-width",
        "vehicle-wheelbase",
        "circuit-trace",
        "cad-hole",
        "inventory-shortage",
        "grid-area",
        "grid-symmetry",
    ] = "reachability"
    difficulty: Literal["easy", "medium", "hard"]
    taskCount: int = Field(ge=1, le=25, strict=True)
    seed: str = Field(min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    notes: str = Field(default="", max_length=2000)
    mode: Literal["network-comparison", "controlled-network-benchmark"] | None = None

    @field_validator("name")
    @classmethod
    def nonempty_name(cls, value):
        if len(value.strip()) < 3:
            raise ValueError("Name must contain at least 3 non-padding characters")
        return value

    @model_validator(mode="after")
    def valid_family_question_pair(self):
        allowed = FAMILY_QUESTION_TYPES.get(self.family, ())
        if self.questionType not in allowed:
            raise ValueError(
                f"Question type '{self.questionType}' is not valid for family '{self.family}'. Allowed: {', '.join(allowed)}"
            )
        if self.mode in (COMPARISON_MODE, CONTROLLED_MODE) and (
            self.family != "network-diagrams" or self.questionType != "reachability" or self.taskCount > 8
        ):
            raise ValueError("Network benchmarks require Reachability and 1 to 8 sets.")
        return self


class WorkbookRequest(BaseModel):
    content: str = Field(min_length=1, max_length=5_400_000)


class ImportedImage(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=180)
    image: str = Field(min_length=1, max_length=16_000_000)
    question: str = Field(min_length=3, max_length=1000)
    answer: str = Field(min_length=1, max_length=200)
    confirmed: Literal[True]


class ImageImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=3, max_length=80)
    family: str
    images: list[ImportedImage] = Field(min_length=1, max_length=25)


class SalesRow(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    period: str = Field(min_length=1, max_length=30)
    amount: str = Field(min_length=1, max_length=30)


class SalesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    rows: list[SalesRow] = Field(min_length=2, max_length=12)
    title: str = Field(default="", max_length=60)
    unit: str = Field(default="INR", min_length=1, max_length=16)
    questionType: Literal["highest-sales", "lowest-sales", "largest-increase"]

    def configuration(self):
        config = dict(self.model_dump(), mode="monthly-sales", family="financial-charts", seed="",
                      source="User-provided data", difficulty="medium", taskCount=1, name=self.title or "Gross sales")
        try:
            monthly_sales.calculate(monthly_sales.build_spec(config))
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return config


class InvestigationRequest(BaseModel):
    kind: Literal["blind", "route"]
    scope: Literal["failed-links"] | None = None
    model: str = Field(min_length=1, max_length=180)


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(min_length=1, max_length=180)
    stopOnEmptyLimit: bool = False
    reasoningEffort: Literal["none"] | None = None
    maxOutputTokens: Literal[1024, 4096, 8192] = 1024


class SceneGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    prompt: str = Field(min_length=1, max_length=2048)


class Oval(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    left: float = Field(ge=0, le=1)
    top: float = Field(ge=0, le=1)
    right: float = Field(ge=0, le=1)
    bottom: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def has_area(self):
        if self.right - self.left < 0.01 or self.bottom - self.top < 0.01:
            raise ValueError("Draw an oval around the visible object.")
        return self


class SceneReviewRequest(BaseModel):
    annotation: Oval
    subject: str = Field(default="", max_length=80)
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=500)
    referenceAnswer: str = Field(min_length=1, max_length=200)
    confirmed: bool

    @field_validator("confirmed")
    @classmethod
    def must_be_confirmed(cls, value):
        if not value:
            raise ValueError("Confirm that the answer is supported by the image.")
        return value


def api_router(store, evaluation_provider=None, scene_provider=None):
    router = APIRouter(prefix="/api")
    def vision():
        return evaluation_provider if evaluation_provider is not None else OpenRouter()
    scenes = scene_provider if scene_provider is not None else CloudflareScenes()

    def saved_evaluations(experiment_id, tasks=None):
        runs = store.evaluations(experiment_id)
        if runs:
            tasks = store.tasks(experiment_id) if tasks is None else tasks
            for run in runs:
                run["metrics"] = run_metrics(tasks, run["results"])
        return runs

    @router.get("/submission/evidence")
    def submission_evidence():
        import json
        path=Path(__file__).resolve().parent.parent / "submission" / "requirement-evidence.json"
        if not path.is_file():
            raise HTTPException(503, "Generate the submission audit using python -m backend.submission_audit.")
        return json.loads(path.read_text(encoding="utf-8"))

    @router.get("/studies/{slug}")
    def saved_study(slug: Literal["cross-family", "difficulty-sweep", "understanding", "teach", "trust-audit"]):
        import json
        root=Path(__file__).resolve().parent.parent
        path=root / "submission" / ("trust-audit.json" if slug == "trust-audit" else f"{slug}-results.json")
        if slug == "teach":
            # Until a training run is graded, show the rule that was fixed before it.
            graded = path.is_file()
            report = json.loads((path if graded else root / "benchmarks" / "teach-v1.json").read_text(encoding="utf-8"))
            card = root / "submission" / "teach-dataset-card.json"
            if card.is_file():
                report = dict(report, datasetCard=json.loads(card.read_text(encoding="utf-8")))
            return dict(report, status="graded" if graded else "pending")
        if not path.is_file():
            command = dict(understanding="understanding --report", **{"trust-audit": "trust_audit"}).get(slug, "cross_family --report")
            raise HTTPException(503, f"Generate the report using python -m backend.{command}.")
        return json.loads(path.read_text(encoding="utf-8"))

    @router.get("/health")
    def health():
        return {"status": "ok"}

    @router.get("/evaluation/options")
    def evaluation_options():
        options = vision().options()
        if evaluation_provider is None:
            nvidia_models = NvidiaVision().options()["models"]
            other_models = [model for model in options["models"] if model != NVIDIA_MODEL]
            options = dict(options, models=[*other_models, *nvidia_models], nvidiaModel=NVIDIA_MODEL)
        if evaluation_provider is None and LocalVision.enabled():
            local_models = LocalVision().options()["models"]
            options = dict(options, models=[*local_models, *options["models"]], localModels=LocalVision.model_ids)
            if local_models:
                options["localModel"] = local_models[0]
        # Set only by the free hosted build, where a restart stops a live run part-way and clears what it saved.
        if read_settings(("EKAYANTRA_HOSTED_DEMO",))["EKAYANTRA_HOSTED_DEMO"] == "1":
            options = dict(options, hostedDemo=True)
        return options

    @router.get("/models")
    def models():
        provider = vision()
        checks = store.checks()
        def status(name, model, configured):
            check = checks.get((name, model)) if configured else None
            state = "Configured" if configured else "Missing configuration"
            if check:
                state = "Last check succeeded" if check["succeeded"] else "Last check failed"
            return {"provider": name, "model": model, "status": state, "check": check}
        opts = provider.options()
        ids = getattr(provider, "models", opts["models"]) or [""]
        entries = [status(opts["provider"], model, bool(opts["models"])) for model in ids]
        if evaluation_provider is None:
            entries.append(status(NVIDIA_PROVIDER, NVIDIA_MODEL, bool(NvidiaVision().options()["models"])))
        if evaluation_provider is None and LocalVision.enabled():
            local_models = LocalVision().options()["models"]
            for model in LocalVision.model_ids:
                entries.append(status(LocalVision.name, model, True) if model in local_models else
                               {"provider": LocalVision.name, "model": model, "status": "Offline", "check": None})
        if isinstance(scenes, CloudflareScenes):
            entries.append(status("Cloudflare", SCENE_MODEL, all(scenes._credentials())))
        else:
            entries.append(status("Mock image provider", SCENE_MODEL, True))
        return entries

    @router.post("/scenes/generate", status_code=201)
    def generate_scene(
        body: SceneGenerateRequest,
        idempotency_key: str = Header(min_length=8, max_length=100),
    ):
        try:
            return generate_described_scene(store, scenes, body.prompt, idempotency_key)
        except SceneError as error:
            raise HTTPException(error.status, str(error)) from None

    @router.post("/experiments/{experiment_id}/scene-revision", status_code=201)
    def revise_scene(experiment_id: str, idempotency_key: str = Header(min_length=8, max_length=100)):
        record = store.experiment(experiment_id)
        if not record or record.get("mode") != "described-scene":
            raise HTTPException(404, "Scene not found.")
        try:
            return generate_described_scene(store, scenes, record["scenePrompt"], "revision:" + idempotency_key,
                                            original=store.tasks(experiment_id)[0])
        except SceneError as error:
            raise HTTPException(error.status, str(error)) from None

    @router.put("/experiments/{experiment_id}/scene-review")
    def review_scene(experiment_id: str, body: SceneReviewRequest):
        try:
            return review_described_scene(store, experiment_id, body.question, body.referenceAnswer,
                                          body.annotation.model_dump(), body.subject)
        except SceneError as error:
            raise HTTPException(error.status, str(error)) from None

    @router.get("/experiments/{experiment_id}/evaluations")
    def evaluations(experiment_id: str):
        if not store.experiment(experiment_id):
            raise HTTPException(404, "Experiment not found in backend storage.")
        return saved_evaluations(experiment_id)

    def investigation_provider(model):
        provider = LocalVision() if evaluation_provider is None and model.startswith("local/") and LocalVision.enabled() else vision()
        if model not in provider.options()["models"]:
            raise HTTPException(422, "Select an available model configured on the backend.")
        if isinstance(provider, OpenRouter) and not provider.free_only:
            raise HTTPException(422, "These investigations require EKAYANTRA_FREE_ONLY=1 for hosted calls.")
        return provider

    @router.get("/experiments/{experiment_id}/challenge")
    def judges_challenge(experiment_id: str):
        from .challenge import challenge_html
        record=store.experiment(experiment_id)
        if not record:
            raise HTTPException(404,"Experiment not found.")
        report=dict(experiment=record,tasks=store.tasks(experiment_id),evaluations=store.evaluations(experiment_id))
        # The website links family images instead of embedding them, so the page stays light.
        return Response(challenge_html(store,report,inline=False,per_family=4),media_type="text/html")

    @router.get("/experiments/{experiment_id}/investigations")
    def investigations(experiment_id: str):
        from .investigations import runs
        return runs(store, experiment_id)

    @router.post("/experiments/{experiment_id}/investigations/plan")
    def investigation_plan(experiment_id: str, body: InvestigationRequest):
        from .investigations import plan
        try:
            return plan(store, experiment_id, body.kind, body.model, investigation_provider(body.model), body.scope)
        except (ValueError, OSError) as error:
            raise HTTPException(422, str(error)) from None

    @router.post("/experiments/{experiment_id}/investigations", status_code=202)
    def investigation_start(experiment_id: str, body: InvestigationRequest, background: BackgroundTasks,
                            idempotency_key: str = Header(min_length=8, max_length=100)):
        from .investigations import start, execute
        provider = investigation_provider(body.model)
        try:
            run, created = start(store, experiment_id, body, idempotency_key, provider)
        except (ValueError, OSError) as error:
            raise HTTPException(422, str(error)) from None
        except sqlite3.IntegrityError:
            raise HTTPException(409, "An investigation is already active.") from None
        if created:
            background.add_task(execute, store, provider, run)
        return run

    @router.post("/experiments/{experiment_id}/investigations/{run_id}/resume")
    def investigation_resume(experiment_id: str, run_id: str, background: BackgroundTasks):
        from .investigations import resume, execute, runs
        old = next((r for r in runs(store,experiment_id) if r["id"]==run_id),None)
        if not old:
            raise HTTPException(404,"Investigation not found.")
        provider = investigation_provider(old["model"])
        try:
            run = resume(store,experiment_id,run_id)
        except (ValueError, sqlite3.IntegrityError) as error:
            raise HTTPException(409,str(error)) from None
        background.add_task(execute,store,provider,run)
        return run

    @router.get("/experiments/{experiment_id}/investigations/{run_id}/inputs/{index}")
    def investigation_input(experiment_id: str,run_id: str,index: int, overlay: bool=False):
        from .investigations import runs, neutral, route_image
        run=next((r for r in runs(store,experiment_id) if r["id"]==run_id),None)
        if not run or not 0<=index<len(run["items"]):
            raise HTTPException(404,"Input not found.")
        item=run["items"][index]
        try:
            png = route_image(store,item) if overlay and item.get("result") else read_question_png(store,item["task"])
            if item["condition"]=="hidden":
                png=neutral(png)
        except OSError:
            raise HTTPException(409,"The frozen input image changed.") from None
        return Response(png,media_type="image/png")

    @router.post("/experiments/{experiment_id}/evaluations", status_code=202)
    def evaluate(
        experiment_id: str,
        body: EvaluationRequest,
        background: BackgroundTasks,
        idempotency_key: str = Header(min_length=8, max_length=100),
    ):
        provider = vision()
        if evaluation_provider is None:
            if body.model == NVIDIA_MODEL:
                provider = NvidiaVision()
            elif body.model.startswith("local/") and LocalVision.enabled():
                provider = LocalVision()
        from .investigations import runs as investigation_runs
        if any(r["status"]=="running" for r in investigation_runs(store,experiment_id)):
            raise HTTPException(409,"Wait for the active investigation before starting an evaluation.")
        options = provider.options()
        if isinstance(provider, LocalVision) and not options["models"]:
            raise HTTPException(503, "Start the local vision server and refresh the model list.")
        if isinstance(provider, NvidiaVision) and not options["models"]:
            raise HTTPException(503, "Configure NVIDIA_API_KEY on the backend and refresh the model list.")
        if not options["models"]:
            raise HTTPException(503, "Configure an OpenRouter key or key pool and at least one vision model on the backend.")
        if body.model not in options["models"]:
            raise HTTPException(422, "Select a vision model configured on the backend.")
        record = store.experiment(experiment_id)
        if not record:
            raise HTTPException(404, "Experiment not found in backend storage.")
        if record.get("verificationStatus") == "needs-review":
            raise HTTPException(409, REVIEW_REQUIRED)
        settings = provider.request_settings() if isinstance(provider, OpenRouter) else None
        if body.reasoningEffort and (settings is None or body.model != "nvidia/nemotron-3.5-super-vl:free"):
            raise HTTPException(422, "Direct answers are available for the free Nemotron vision model.")
        if settings is not None:
            if body.stopOnEmptyLimit:
                settings["stopOnEmptyLimit"] = True
            if body.reasoningEffort:
                settings["reasoningEffort"] = body.reasoningEffort
            settings["maxOutputTokens"] = body.maxOutputTokens
        run = new_evaluation(record, body.model, options["provider"], settings)
        if isinstance(provider, NvidiaVision):
            run.update(providerApi="chat/completions", trackInFlight=True, requestSettings={
                "maxOutputTokens": NVIDIA_MAX_TOKENS, "reasoningEffort": "none",
            })
        if record.get("mode") == CONTROLLED_MODE:
            tasks = store.tasks(experiment_id)
            if len(tasks) != record["taskCount"] or input_fingerprint(record, tasks) != record.get("inputFingerprint"):
                raise HTTPException(409, "The saved task inputs differ from the frozen benchmark.")
            run["inputFingerprint"] = record["inputFingerprint"]
            if isinstance(provider, LocalVision):
                run["requestSettings"] = {"responseInstruction": provider.binary_instruction,
                                          "maxOutputTokens": 128, "temperature": 0}
            if isinstance(provider, NvidiaVision):
                run["requestSettings"]["responseInstruction"] = "Answer with one word, Yes or No."
        try:
            saved, created = store.enqueue_evaluation(run, idempotency_key)
        except sqlite3.IntegrityError as error:
            if getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY:
                raise HTTPException(404, "Experiment not found in backend storage.") from error
            raise HTTPException(409, "An evaluation is already running. Try again after it finishes.") from error
        if saved["model"] != body.model:
            raise HTTPException(409, "This submission key was already used for a different model.")
        if settings and (saved.get("requestSettings") or {}).get("maxOutputTokens", 1024) != body.maxOutputTokens:
            raise HTTPException(409, "This submission key was already used with a different output limit.")
        if settings and (saved.get("requestSettings") or {}).get("stopOnEmptyLimit", False) != body.stopOnEmptyLimit:
            raise HTTPException(409, "This submission key was already used with a different stop condition.")
        if not isinstance(provider, NvidiaVision) and (saved.get("requestSettings") or {}).get("reasoningEffort") != body.reasoningEffort:
            raise HTTPException(409, "This submission key was already used with different reasoning settings.")
        if created:
            background.add_task(run_evaluation, store, provider, run)
        return saved

    def preview(config):
        with TemporaryDirectory(dir=store.staging) as directory:
            scratch = Store(Path(directory))
            try:
                record = generate_experiment(scratch, dict(config, taskCount=1), "local-preview")
            except ValueError as error:
                raise HTTPException(422, str(error)) from error
            task = scratch.tasks(record["id"])[0]
            for field, suffix in (("questionImage", ".png"), ("explanationImage", ".explanation.png")):
                png = (scratch.images / (task["id"] + suffix)).read_bytes()
                task[field] = "data:image/png;base64," + b64encode(png).decode("ascii")
            return task

    @router.post("/charts/workbook")
    def read_workbook(body: WorkbookRequest):
        from .imports import spreadsheet
        try:
            return spreadsheet(body.content)
        except Exception:
            raise HTTPException(422, "Could not read the Excel file. Use a valid .xlsx workbook under 4 MB with a header row and saved cell values.") from None

    @router.post("/images/import", status_code=201)
    def upload_images(body: ImageImportRequest, idempotency_key: str = Header(min_length=8, max_length=100)):
        from .imports import import_images
        if body.family not in FAMILY_QUESTION_TYPES:
            raise HTTPException(422, "Choose a supported image family.")
        if sum(len(i.image) for i in body.images)>48_000_000:
            raise HTTPException(422, "Import fewer images at once. The batch limit is 36 MB.")
        try:
            return import_images(store, body, "upload:" + idempotency_key)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None

    @router.post("/charts/preview")
    def preview_sales(body: SalesRequest):
        return preview(body.configuration())

    @router.post("/charts/save", status_code=201)
    def save_sales(body: SalesRequest, idempotency_key: str = Header(min_length=8, max_length=100)):
        try:
            return generate_experiment(store, body.configuration(), "sales:" + idempotency_key)
        except RequestConflict as error:
            raise HTTPException(409, str(error)) from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @router.post("/experiments/preview")
    def preview_generated(body: GenerateRequest):
        return preview(body.model_dump(exclude_none=True))

    @router.post("/experiments/generate")
    def generate(body: GenerateRequest, idempotency_key: str = Header(min_length=8, max_length=100)):
        try:
            return generate_experiment(store, body.model_dump(exclude_none=True), idempotency_key)
        except RequestConflict as error:
            raise HTTPException(409, str(error)) from error
        except sqlite3.OperationalError as error:
            raise HTTPException(503, "Storage is busy or unavailable. Check backend disk access and retry this submission.") from error
        except Exception as error:
            logging.exception("Experiment generation rejected")
            raise HTTPException(500, "Generation failed. No partial experiment was saved. Check the backend logs for the cause before retrying.") from error

    @router.get("/experiments")
    def experiments():
        return store.experiments()

    @router.get("/experiments/{experiment_id}")
    def experiment(experiment_id: str):
        record = store.experiment(experiment_id)
        if not record:
            raise HTTPException(404, "Experiment not found in backend storage.")
        return {"experiment": record, "tasks": store.tasks(experiment_id)}

    @router.get("/experiments/{experiment_id}/reproducibility")
    def reproducibility_latest(experiment_id: str):
        from . import reproducibility
        if not store.experiment(experiment_id):
            raise HTTPException(404, "Experiment not found in backend storage.")
        return {"latest": reproducibility.latest(store, experiment_id), "history": reproducibility.history(store, experiment_id)}

    @router.get("/experiments/{experiment_id}/reproducibility/{check_id}/images/{task_id}")
    def reproducibility_image(experiment_id: str, check_id: str, task_id: str):
        from . import reproducibility
        path = reproducibility.regenerated_image(store, experiment_id, check_id, task_id)
        if path is None:
            raise HTTPException(404, "That regenerated image is not stored.")
        return FileResponse(path, media_type="image/png")

    @router.post("/experiments/{experiment_id}/reproducibility")
    def reproducibility_check(experiment_id: str):
        from . import reproducibility
        try:
            return {"latest": reproducibility.run_check(store, experiment_id)}
        except KeyError:
            raise HTTPException(404, "Experiment not found in backend storage.") from None
        except reproducibility.CheckRunning as error:
            raise HTTPException(409, str(error)) from None

    def experiment_report(experiment_id: str):
        record = store.experiment(experiment_id)
        if not record:
            raise HTTPException(404, "Experiment not found in backend storage.")
        tasks = store.tasks(experiment_id)
        return {"experiment": record, "tasks": tasks, "evaluations": saved_evaluations(experiment_id, tasks)}

    @router.get("/experiments/{experiment_id}/export")
    def export_experiment(experiment_id: str):
        return JSONResponse(
            content=experiment_report(experiment_id),
            headers={"Content-Disposition": f'attachment; filename="ekayantra-{experiment_id[:12]}.json"'},
        )

    @router.get("/experiments/{experiment_id}/judge-package")
    def export_judge_package(experiment_id: str):
        report = experiment_report(experiment_id)
        if report["experiment"].get("mode") != CONTROLLED_MODE:
            raise HTTPException(422, "Judge packages are available for the Controlled Network Benchmark.")
        try:
            package = make_judge_package(store, report)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return Response(package, media_type="application/zip", headers={
            "Content-Disposition": f'attachment; filename="ekayantra-judge-{experiment_id[:12]}.zip"',
            "Cache-Control": "no-store",
        })

    @router.delete("/experiments/{experiment_id}")
    def delete_experiment(experiment_id: str):
        try:
            removed = store.delete_experiment(experiment_id)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        if removed is None:
            raise HTTPException(404, "Experiment not found in backend storage.")
        return {"deleted": experiment_id, "removedTasks": len(removed)}

    @router.get("/experiments/{experiment_id}/benchmark")
    def export_benchmark(experiment_id: str):
        record = store.experiment(experiment_id)
        if not record:
            raise HTTPException(404, "Experiment not found in backend storage.")
        if record.get("verificationStatus") == "needs-review":
            raise HTTPException(409, REVIEW_REQUIRED)
        tasks = store.tasks(experiment_id)
        if len(tasks) != record["taskCount"]:
            raise HTTPException(409, "Saved tasks changed while exporting the benchmark. Refresh and retry.")
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            try:
                write_benchmark_inputs(archive, store, tasks, question_only=record.get("mode") == CONTROLLED_MODE)
            except ValueError as error:
                raise HTTPException(409, str(error)) from error
        return Response(
            content=buffer.getvalue(), media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="ekayantra-benchmark-{experiment_id[:12]}.zip"'},
        )

    @router.get("/tasks")
    def tasks():
        return store.tasks()

    def get_task(task_id):
        task = store.task(task_id) if re.fullmatch(r"[0-9a-f]{32}", task_id) else None
        if not task:
            raise HTTPException(404, "Task not found.")
        return task

    @router.get("/tasks/{task_id}/model-input")
    def model_input(task_id: str):
        task = get_task(task_id)
        if task.get("verificationStatus") == "needs-review":
            raise HTTPException(409, REVIEW_REQUIRED)
        model_input = {"question": task["question"], "image": task["modelInputImage"]}
        if task.get("configuration", {}).get("mode") != CONTROLLED_MODE:
            model_input["instructions"] = task["assumptions"]
        return model_input

    @router.get("/tasks/{task_id}/image")
    def image(task_id: str, expected_hash: str | None = None):
        task = get_task(task_id)
        if expected_hash is not None:
            if expected_hash != task.get("imageSha256"):
                raise HTTPException(409, "The saved task image differs from the evaluation input.")
            try:
                return Response(read_question_png(store, task), media_type="image/png")
            except OSError:
                raise HTTPException(409, "The saved input image is missing or changed.") from None
        return FileResponse(store.images / f"{task_id}.png", media_type="image/png", filename=f"{task_id}.png")

    @router.get("/tasks/{task_id}/views")
    def views(task_id: str):
        task = get_task(task_id)
        if task.get("verificationStatus") != "verified":
            return {"views": []}
        return {"views": task_views(task)}

    @router.get("/tasks/{task_id}/explanation")
    def explanation(task_id: str):
        task = get_task(task_id)
        if task["questionType"] == "described-scene":
            try:
                return Response(scene_proof(store, task), media_type="image/png", headers={"Cache-Control":"no-store"})
            except SceneError as error:
                raise HTTPException(error.status, str(error)) from None
        path = store.images / f"{task_id}.explanation.png"
        if not path.is_file():
            raise HTTPException(404, "Explanation image is not available for this task.")
        return FileResponse(path, media_type="image/png")

    return router
