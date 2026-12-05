"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  DIFFICULTY_META,
  FAMILY_QUESTION_TYPES,
  IMAGE_FAMILIES,
  QUESTION_TYPE_META,
} from "@/data/fixtures";
import { api } from "@/lib/backend";
import { difficultyHint } from "@/data/difficultyHints";
import {
  DifficultyLevel,
  ExperimentRecord,
  ImageFamilyId,
  QuestionType,
  VisualTask,
} from "@/types/ekayantra";
import { FamilyPicker } from "./FamilyPicker";
import { ImageImport } from "./ImageImport";
import { SalesForm } from "./SalesForm";
import { DescribeSceneForm } from "./DescribeSceneForm";
import { TaskPreview } from "./TaskPreview";

function generateSeed(): string {
  const num = Math.floor(1000 + Math.random() * 9000);
  return `ek-${num}`;
}

export function CreateExperimentForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const paramFamily = searchParams.get("family") as ImageFamilyId | null;
  const initialFamily: ImageFamilyId =
    paramFamily && FAMILY_QUESTION_TYPES[paramFamily]
      ? paramFamily
      : "network-diagrams";

  const [name, setName] = useState("");
  const [family, setFamily] = useState<ImageFamilyId>(initialFamily);
  const [questionType, setQuestionType] = useState<QuestionType>(
    FAMILY_QUESTION_TYPES[initialFamily][0],
  );
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("medium");
  const [taskCount, setTaskCount] = useState("10");
  const [setCount, setSetCount] = useState("4");
  const [mode, setMode] = useState<"standard" | "network-comparison" | "controlled-network-benchmark">("standard");
  const comparison = mode !== "standard";
  const controlled = mode === "controlled-network-benchmark";
  const diagramsPerSet = controlled ? 4 : 3;
  const taskCountInput = comparison ? setCount : taskCount;
  const maxCount = comparison ? 8 : 25;
  const [seed, setSeed] = useState("ek-4821");
  const [notes, setNotes] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitError, setSubmitError] = useState<string | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const inFlight = useRef(false);
  const submission = useRef<{ body: string; key: string } | null>(null);

  const [source, setSource] = useState("sample");
  const [preview, setPreview] = useState<{key:string;task:VisualTask}>();
  const [previewBusy,setPreviewBusy] = useState(false);
  const [previewError,setPreviewError] = useState<{key:string;text:string}>();
  const previewBody = JSON.stringify({name:"Preview", family, questionType, difficulty, seed:seed.trim(), taskCount:1, ...(comparison ? {mode} : {})});
  useEffect(() => {
    if (source !== "sample" || family !== "network-diagrams") return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const task = await api<VisualTask>("/experiments/preview", {method:"POST", headers:{"Content-Type":"application/json"}, body:previewBody, signal:controller.signal});
        if (!controller.signal.aborted) setPreview({key:previewBody, task});
      } catch (error) {
        if (!controller.signal.aborted) setPreviewError({key:previewBody, text:error instanceof Error ? error.message : "Preview unavailable."});
      }
    }, 350);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [previewBody, family, source]);

  async function loadPreview() {
    setPreviewBusy(true); setPreviewError(undefined);
    try {
      const task = await api<VisualTask>("/experiments/preview",{method:"POST",headers:{"Content-Type":"application/json"},body:previewBody});
      setPreview({key:previewBody,task});
    } catch (e) {setPreviewError({key:previewBody,text:e instanceof Error?e.message:"Preview failed."});}
    finally {setPreviewBusy(false);}
  }

  const allowedQuestionTypes = FAMILY_QUESTION_TYPES[family];
  const selectedFamilyMeta =
    IMAGE_FAMILIES.find((item) => item.id === family) ?? IMAGE_FAMILIES[0];

  const handleFamilyChange = (nextFamily: ImageFamilyId) => {
    setFamily(nextFamily);
    setSource("sample");
    setErrors({}); setSubmitError(null);
    if (nextFamily !== "network-diagrams") setMode("standard");
    const validTypes = FAMILY_QUESTION_TYPES[nextFamily];
    if (!validTypes.includes(questionType)) {
      setQuestionType(validTypes[0]);
    }
  };

  const validate = (): {
    valid: boolean;
    parsedCount: number;
    trimmedName: string;
    trimmedSeed: string;
  } => {
    const nextErrors: Record<string, string> = {};
    const trimmedName = name.trim();
    const trimmedSeed = seed.trim();
    const parsedCount = Number(taskCountInput);

    if (trimmedName.length < 3) {
      nextErrors.name = "Enter an experiment name of at least 3 characters.";
    } else if (trimmedName.length > 80) {
      nextErrors.name = "Experiment name must be 80 characters or fewer.";
    }

    if (!FAMILY_QUESTION_TYPES[family]?.includes(questionType)) {
      nextErrors.family =
        "Selected question type does not match the chosen image family.";
    }

    if (
      !Number.isInteger(parsedCount) ||
      parsedCount < 1 ||
      parsedCount > maxCount
    ) {
      nextErrors.taskCount = `Enter a whole number from 1 to ${maxCount}.`;
    }

    if (trimmedSeed.length < 2 || trimmedSeed.length > 80) {
      nextErrors.seed =
        "Provide a seed (2–80 characters) so generation remains reproducible.";
    } else if (!/^[a-zA-Z0-9_-]+$/.test(trimmedSeed)) {
      nextErrors.seed =
        "Use only letters, numbers, hyphens, or underscores in the seed.";
    }

    setErrors(nextErrors);
    const first = nextErrors.name ? "experiment-name" : nextErrors.taskCount ? "task-count" : nextErrors.seed ? "reproducibility-seed" : null;
    if (first) document.getElementById(first)?.focus();
    return {
      valid: Object.keys(nextErrors).length === 0,
      parsedCount,
      trimmedName,
      trimmedSeed,
    };
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (inFlight.current) return;
    setSubmitError(null);
    const check = validate();
    if (!check.valid) return;
    const body = JSON.stringify({
      name: check.trimmedName,
      family,
      questionType,
      difficulty,
      taskCount: check.parsedCount,
      seed: check.trimmedSeed,
      notes: notes.trim(),
      ...(comparison ? { mode } : {}),
    });
    inFlight.current = true;
    setSubmitting(true);
    try {
      if (submission.current?.body !== body) {
        const key = Array.from(
          crypto.getRandomValues(new Uint32Array(4)),
          (value) => value.toString(16).padStart(8, "0"),
        ).join("");
        submission.current = { body, key };
      }
      const result = await api<ExperimentRecord>("/experiments/generate", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": submission.current.key,
        },
        body,
      });
      router.push(`/experiments/${result.id}`);
    } catch (error) {
      setSubmitError(
        error instanceof Error
          ? error.message
          : "Generation failed. Retry this submission.",
      );
      inFlight.current = false;
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <header className="page-heading">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight text-[#252A30]">
            Create experiment
          </h1>
          <p className="text-sm text-[#5A626C]">
            Choose a visual task, set its inputs, and inspect what the model will see.
          </p>
        </div>

      </header>
      <FamilyPicker value={family} disabled={submitting} onChange={handleFamilyChange}/>
      <div className="source-studio creation-sources" role="group" aria-label="Data source">
        {[["sample","Generate sample data","Create a verified visual benchmark"],
          ...(family==="financial-charts"?[["user","Use my data","Excel or your own monthly values"]]:[]),
          ...(family==="object-scenes"?[["scene","Describe a scene","Generate a picture from words"]]:[]),
          ["upload","Upload images","Pictures or a folder you already have"]
        ].map(([id,title,caption])=><button type="button" className="source-card" key={id} aria-pressed={source===id} onClick={()=>setSource(id)} disabled={submitting}><strong>{title}</strong><small>{caption}</small></button>)}
      </div>
      {source === "upload" ? <ImageImport key={family} family={family}/> : source === "user" ? <SalesForm/> : source === "scene" ? <div className="generator-grid"><DescribeSceneForm/><TaskPreview><p>Generate a scene to open its saved image and review tools.</p></TaskPreview></div> :
      <div className="generator-grid">
      <form
        onSubmit={handleSubmit}
        noValidate
        className="panel creation-form space-y-5"
      >
        <h2>Task settings</h2>
        <fieldset disabled={submitting} className="space-y-6 disabled:opacity-70">
          {/* Experiment Name */}
          <div className="space-y-1.5">
            <label
              htmlFor="experiment-name"
              className="block text-sm font-medium text-[#252A30]"
            >
              Experiment name
            </label>
            <input
              id="experiment-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Campus Core Failover Check"
              aria-invalid={Boolean(errors.name)}
              aria-describedby={errors.name ? "name-error" : "name-help"}
              className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-2 text-sm text-[#252A30] placeholder:text-[#868E98] focus:border-[#4779A8]"
            />
            {errors.name ? (
              <p id="name-error" className="text-xs text-[#9E3B2B]">
                {errors.name}
              </p>
            ) : (
              <p id="name-help" className="text-xs text-[#5A626C]">
                Appears in your experiment library.
              </p>
            )}
          </div>

          {family === "network-diagrams" && (
            <div className="space-y-1.5">
              <label
                htmlFor="experiment-mode"
                className="block text-sm font-medium text-[#252A30]"
              >
                Experiment mode
              </label>
              <select
                id="experiment-mode"
                value={mode}
                onChange={(event) => {
                  const nextMode = event.target.value as typeof mode;
                  setMode(nextMode);
                  if (nextMode !== "standard") setQuestionType("reachability");
                }}
                className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-2 text-sm text-[#252A30]"
              >
                <option value="standard">Individual tasks</option>
                <option value="network-comparison">Network comparison</option>
                <option value="controlled-network-benchmark">Controlled Network Benchmark</option>
              </select>
              {comparison && (
                <p className="text-xs text-[#5A626C]">
                  {controlled
                    ? "Each set has the original, a rearranged layout, an essential link failure, and a different failure with a surviving route."
                    : "Each set has an original diagram, a rearranged layout, and one failed link."}
                </p>
              )}
            </div>
          )}

          {/* Question Type & Difficulty */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div className="space-y-1.5">
              <label
                htmlFor="question-type"
                className="block text-sm font-medium text-[#252A30]"
              >
                Question type
              </label>
              <select
                id="question-type"
                disabled={comparison}
                value={questionType}
                onChange={(e) => setQuestionType(e.target.value as QuestionType)}
                className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-2 text-sm text-[#252A30]"
              >
                {allowedQuestionTypes.map((key) => (
                  <option key={key} value={key}>
                    {QUESTION_TYPE_META[key].label}
                  </option>
                ))}
              </select>
              <p className="text-xs text-[#5A626C] leading-relaxed">
                {QUESTION_TYPE_META[questionType].shortDescription}
              </p>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="difficulty"
                className="block text-sm font-medium text-[#252A30]"
              >
                Difficulty
              </label>
              <select
                id="difficulty"
                value={difficulty}
                onChange={(e) =>
                  setDifficulty(e.target.value as DifficultyLevel)
                }
                className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-2 text-sm text-[#252A30]"
              >
                {(Object.keys(DIFFICULTY_META) as DifficultyLevel[]).map(
                  (key) => (
                    <option key={key} value={key}>
                      {DIFFICULTY_META[key].label}
                    </option>
                  ),
                )}
              </select>
              <p className="text-xs text-[#5A626C] leading-relaxed">
                {difficultyHint(family, difficulty)}
              </p>
            </div>
          </div>

          {/* Task Count & Reproducibility Seed */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div className="space-y-1.5">
              <label
                htmlFor="task-count"
                className="block text-sm font-medium text-[#252A30]"
              >
                {comparison ? "Comparison sets" : "Task count"}
              </label>
              <input
                id="task-count"
                type="number"
                min={1}
                max={maxCount}
                value={taskCountInput}
                onChange={(e) =>
                  (comparison ? setSetCount : setTaskCount)(e.target.value)
                }
                aria-invalid={Boolean(errors.taskCount)}
                aria-describedby={
                  errors.taskCount ? "task-count-error" : "task-count-help"
                }
                className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-2 text-sm font-mono text-[#252A30]"
              />
              {errors.taskCount ? (
                <p id="task-count-error" className="text-xs text-[#9E3B2B]">
                  {errors.taskCount}
                </p>
              ) : (
                <p id="task-count-help" className="text-xs text-[#5A626C]">
                  {comparison
                    ? `Choose 1 to 8 sets. Each set generates ${diagramsPerSet} tasks.`
                    : "Choose 1 to 25 tasks to generate and verify."}
                </p>
              )}
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="reproducibility-seed"
                className="block text-sm font-medium text-[#252A30]"
              >
                Reproducibility seed
              </label>
              <div className="flex gap-2">
                <input
                  id="reproducibility-seed"
                  type="text"
                  value={seed}
                  onChange={(e) => setSeed(e.target.value)}
                  aria-invalid={Boolean(errors.seed)}
                  aria-describedby={errors.seed ? "seed-error" : "seed-help"}
                  className="flex-1 rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-2 text-sm font-mono text-[#252A30]"
                />
                <button
                  type="button"
                  onClick={() => setSeed(generateSeed())}
                  className="rounded-md border border-[#D9D5CD] bg-[#F7F5F0] px-3 py-2 text-xs font-medium text-[#252A30] hover:bg-[#ECE8DF]"
                >
                  New seed
                </button>
              </div>
              {errors.seed ? (
                <p id="seed-error" className="text-xs text-[#9E3B2B]">
                  {errors.seed}
                </p>
              ) : (
                <p id="seed-help" className="text-xs text-[#5A626C]">
                  Recorded so images and answers can be regenerated identically.
                </p>
              )}
            </div>
          </div>

          {/* Optional Notes */}
          <div className="space-y-1.5">
            <label
              htmlFor="experiment-notes"
              className="block text-sm font-medium text-[#252A30]"
            >
              Notes <span className="text-[#5A626C] font-normal">(optional)</span>
            </label>
            <textarea
              id="experiment-notes"
              rows={2}
              maxLength={2000}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Hypothesis or visual failure mode to investigate..."
              className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-2 text-sm text-[#252A30] placeholder:text-[#868E98]"
            />
          </div>

          {/* Generation & verification model */}
          <div className="rounded-md border border-[#C7DBEE] bg-[#E8F1FA]/60 px-4 py-3 text-xs text-[#2A537A] leading-relaxed">
            <strong className="font-semibold">Generation model:</strong>{" "}
            {selectedFamilyMeta.modelSummary} The entire batch must pass both
            answer verification and layout validation before it is saved.
          </div>
        </fieldset>

        {submitting && (
          <p role="status" aria-live="polite" className="text-sm text-[#2A537A]">
            Generating, checking answers, and rendering{" "}
            {Number(taskCountInput) * (comparison ? diagramsPerSet : 1)} tasks. Please wait...
          </p>
        )}
        {submitError && (
          <p
            role="alert"
            className="rounded-md border border-[#E9C8BE] bg-[#FDF1ED] px-4 py-3 text-sm text-[#9E3B2B]"
          >
            {submitError}
          </p>
        )}

        <div className="generation-actions pt-2 flex flex-wrap items-center justify-end gap-3 border-t border-[#E4E1DB]">
          <Link
            href="/"
            className="rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-4 py-2 text-sm font-medium text-[#4A525C] hover:bg-[#F7F5F0]"
          >
            Cancel
          </Link>
          <button
            type="submit"
            disabled={submitting}
            className="rounded-md bg-[#4779A8] px-4 py-2 text-sm font-medium text-white hover:bg-[#3A668F] transition-colors motion-reduce:transition-none"
          >
            {submitting ? "Generating..." : "Generate tasks"}
          </button>
        </div>
      </form>
      <TaskPreview key={previewBody} task={preview?.key===previewBody?preview.task:undefined}>
        {(!preview || preview.key !== previewBody) && <div className="preview-placeholder">
          <p>Render a clean image and check the reference answer before saving.</p>
          <button type="button" className="secondary-action" disabled={previewBusy} onClick={loadPreview}>{previewBusy?"Rendering…":"Preview first task"}</button>
        </div>}
        {previewError?.key===previewBody && <p role="alert">{previewError.text}</p>}
      </TaskPreview>
      </div>}
    </div>
  );
}
