"use client";

import { experimentName } from "@/lib/experimentName";
import { useScrollToHash } from "@/lib/useScrollToHash";
import React, { useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  DIFFICULTY_META,
  IMAGE_FAMILIES,
  QUESTION_TYPE_META,
  getTaskById,
} from "@/data/fixtures";
import { api, ExperimentDetail } from "@/lib/backend";
import {
  getServerExperimentsSnapshot,
  loadSavedExperiments,
  subscribeToExperiments,
} from "@/lib/storage";
import { ExperimentRecord, VisualTask } from "@/types/ekayantra";
import { TaskImage, VerificationEvidence } from "@/components/tasks/TaskImage";
import { useBackend } from "@/lib/useBackend";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { DescribedSceneDetails } from "./DescribedSceneDetails";
import { EvaluationPanel } from "./EvaluationPanel";
import { ReproducibilityPanel } from "./ReproducibilityPanel";

const emptySubscribe = () => () => {};

function getStatusBadgeProps(experiment: ExperimentRecord): {
  label: string;
  tone: "info" | "neutral" | "warning";
} {
  if (experiment.verificationStatus === "needs-review") {
    return { label: "Needs review", tone: "warning" };
  }
  if (experiment.verificationStatus === "human-verified") {
    return { label: "Human-verified", tone: "info" };
  }
  if (experiment.origin === "generated") {
    return { label: "Generated · verified", tone: "info" };
  }
  return { label: "Example · fixture preview", tone: "neutral" };
}

function ExperimentDetailContent({
  experiment,
  tasks,
  onRefresh,
}: {
  tasks: VisualTask[];
  experiment: ExperimentRecord;
  onRefresh: () => void;
}) {
  const router = useRouter();
  const [selectedTaskIndex, setSelectedTaskIndex] = useState(0);
  const [showReferenceAnswer, setShowReferenceAnswer] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const [exportNotice, setExportNotice] = useState("");
  async function download(event: React.MouseEvent<HTMLAnchorElement>) {
    event.preventDefault();
    const url = event.currentTarget.href;
    setExportNotice("Preparing download…");
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error("Export failed. Try downloading again.");
      const blobUrl = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") || "")?.[1] ||
        `ekayantra-${experiment.id}.${url.endsWith("/export") ? "json" : "zip"}`;
      link.click();
      setTimeout(()=>URL.revokeObjectURL(blobUrl),60000);
      setExportNotice("Download started · " + link.download);
    } catch (error) {setExportNotice(error instanceof Error ? error.message : "Download failed.");}
  }
  const activeTask = tasks[selectedTaskIndex];
  if (!activeTask) {
    return (
      <p role="alert">
        No saved tasks exist for this experiment. No fixtures were substituted.
      </p>
    );
  }
  const generated = experiment.origin === "generated";
  const isControlled = experiment.mode === "controlled-network-benchmark";
  const isComparison = isControlled || experiment.mode === "network-comparison";
  const isDescribedScene = experiment.mode === "described-scene";
  const isUploaded = experiment.mode === "uploaded-images";
  const badge = getStatusBadgeProps(experiment);

  const handleDelete = async () => {
    if (deleting) return;
    setDeleteError(null);
    setDeleting(true);
    try {
      await api(`/experiments/${experiment.id}`, { method: "DELETE" });
      router.push("/");
    } catch (error) {
      setDeleteError(
        error instanceof Error ? error.message : "Failed to delete experiment.",
      );
      setDeleting(false);
    }
  };

  const familyLabel =
    IMAGE_FAMILIES.find((item) => item.id === experiment.family)?.label ??
    experiment.family;

  return (
    <div className="space-y-6">
      {/* Header and configuration summary */}
      <section className={isComparison ? "experiment-masthead space-y-4" : "space-y-4 pb-5 border-b border-[#E4E1DB]"}>
        <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-2xl font-semibold tracking-tight text-[#252A30]">
                {experimentName(experiment.name)}
              </h1>
              <StatusBadge label={badge.label} tone={badge.tone} />
              <StatusBadge
                label={
                  experiment.evaluationStatus === "evaluated"
                    ? "Evaluated"
                    : "Not evaluated"
                }
                tone={
                  experiment.evaluationStatus === "evaluated"
                    ? "info"
                    : "neutral"
                }
              />
            </div>
            {experiment.notes && (
              <p className="text-sm text-[#5A626C] max-w-2xl">
                {experiment.notes}
              </p>
            )}
          </div>

          <div className="experiment-actions">
          {generated && isControlled && <a href={`/api/experiments/${experiment.id}/judge-package`}
            download onClick={download} className="primary-action" title="Extract and open review.html. No install or API key needed.">Download offline evidence</a>}
          <details className="export-menu"><summary>{generated ? "More actions" : "Experiment actions"}</summary><div className="export-list">
            {generated && (
              <>
                <a
                  href={`/api/experiments/${experiment.id}/export`}
                  download onClick={download}
                  className="inline-flex items-center rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3.5 py-2 text-xs font-medium text-[#252A30] hover:bg-[#F7F5F0]"
                >
                  Download results JSON
                </a>
                {experiment.verificationStatus !== "needs-review" && (
                  <a
                    href={`/api/experiments/${experiment.id}/benchmark`}
                    download onClick={download}
                    className="rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3.5 py-2 text-xs font-medium text-[#4A525C] hover:bg-[#F7F5F0]"
                  >
                    Download benchmark ZIP
                  </a>
                )}
                <button
                  type="button"
                  onClick={() => {
                    if (window.confirm("Delete this experiment and its saved tasks and evaluations?")) void handleDelete();
                  }}
                  disabled={deleting}
                  className="inline-flex items-center rounded-md border border-[#E6CEBF] bg-[#FAF1EB] px-3.5 py-2 text-xs font-medium text-[#854626] hover:bg-[#F5E4D9] disabled:opacity-60"
                >
                  {deleting ? "Deleting..." : "Delete"}
                </button>
              </>
            )}
            <Link
              href={isDescribedScene ? "/experiments/new/scene" : "/experiments/new"}
              className="inline-flex items-center rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3.5 py-2 text-xs font-medium text-[#252A30] hover:bg-[#F7F5F0]"
            >
              {isDescribedScene ? "Describe another scene" : "New experiment"}
            </Link>
          </div></details></div>
        </div>
        {exportNotice && <p role="status">{exportNotice}</p>}
        {deleteError && (
          <p role="alert" className="text-xs text-[#9E3B2B]">
            {deleteError}
          </p>
        )}

        {/* Configuration specification row */}
        {isComparison ? <div className="context-strip"><span>{familyLabel}</span><span>{experiment.taskCount} diagrams · {experiment.comparisonSetCount} sets</span><span>Seed <code>{experiment.seed}</code></span></div> : (        <dl className="grid grid-cols-2 sm:grid-cols-5 gap-3 pt-2">
          <div className="rounded-md border border-[#E4E1DB] bg-[#FFFEFB] px-3.5 py-2.5">
            <dt className="text-[11px] font-medium uppercase tracking-wide text-[#5A626C]">
              Family
            </dt>
            <dd className="mt-0.5 text-sm font-medium text-[#252A30]">
              {familyLabel}
            </dd>
          </div>
          <div className="rounded-md border border-[#E4E1DB] bg-[#FFFEFB] px-3.5 py-2.5">
            <dt className="text-[11px] font-medium uppercase tracking-wide text-[#5A626C]">
              Question type
            </dt>
            <dd className="mt-0.5 text-sm font-medium text-[#252A30]">
              {isComparison
                ? (isControlled ? "Controlled Network Benchmark" : "Network comparison")
                : isUploaded ? "Your own questions" : QUESTION_TYPE_META[experiment.questionType]?.label ??
                  experiment.questionType}
            </dd>
          </div>
          <div className="rounded-md border border-[#E4E1DB] bg-[#FFFEFB] px-3.5 py-2.5">
            <dt className="text-[11px] font-medium uppercase tracking-wide text-[#5A626C]">
              {experiment.mode === "monthly-sales" || isDescribedScene || isUploaded ? "Verification" : "Difficulty"}
            </dt>
            <dd className="mt-0.5 text-sm font-medium text-[#252A30]">
              {experiment.mode === "monthly-sales" ? "Independently checked" : isUploaded ? "Human-verified" : isDescribedScene ? (experiment.verificationStatus==="needs-review" ? "Needs review":"Human-verified") : DIFFICULTY_META[experiment.difficulty].label}
            </dd>
          </div>
          <div className="rounded-md border border-[#E4E1DB] bg-[#FFFEFB] px-3.5 py-2.5">
            <dt className="text-[11px] font-medium uppercase tracking-wide text-[#5A626C]">
              Saved tasks
            </dt>
            <dd className="mt-0.5 text-sm font-mono font-medium text-[#252A30]">
              {experiment.taskCount}
              {isComparison && ` in ${experiment.comparisonSetCount} sets`}
            </dd>
          </div>
          <div className="rounded-md border border-[#E4E1DB] bg-[#FFFEFB] px-3.5 py-2.5 col-span-2 sm:col-span-1">
            <dt className="text-[11px] font-medium uppercase tracking-wide text-[#5A626C]">
              {isDescribedScene ? "Provider" : experiment.mode==="monthly-sales"||isUploaded?"Source":"Seed"}
            </dt>
            <dd className="mt-0.5 text-sm font-mono font-medium text-[#252A30] truncate">
              {isDescribedScene ? (activeTask.provider ?? "Cloudflare FLUX") : experiment.mode==="monthly-sales"?"User-provided data":isUploaded?"Your uploaded images":experiment.seed}
            </dd>
          </div>
        </dl>)}
        {isComparison && <nav className="section-nav" aria-label="Benchmark sections">{experiment.inputFingerprint && <a href="#reproducibility">Reproducibility</a>}<a href="#diagrams">Diagrams</a><a href="#scores">Evaluation results</a><a href="#run-evaluation">Run evaluation</a><Link href={`/experiments/${experiment.id}/investigate?view=challenge`}>Try the judge’s challenge</Link><Link href={`/experiments/${experiment.id}/investigate`}>Blind vs. Sighted</Link><Link href={`/experiments/${experiment.id}/investigate?view=route`}>Show Me the Route</Link></nav>}
      </section>

      {experiment.mode === "controlled-network-benchmark" && <ReproducibilityPanel experimentId={experiment.id} seed={experiment.seed}
        sets={experiment.comparisonSetCount} taskCount={tasks.length} generatorVersion={experiment.generatorVersion} />}

      {isDescribedScene ? (
        <DescribedSceneDetails
          key={activeTask.id}
          experiment={experiment}
          task={activeTask}
          onReviewed={onRefresh}
        />
      ) : isComparison ? (
        <EvaluationPanel experimentId={experiment.id} comparisonTasks={tasks} inputFingerprint={experiment.inputFingerprint} />
      ) : (
        <>
          <div className="rounded-md border border-[#E4E1DB] bg-[#FFFEFB] px-4 py-3 text-xs text-[#5A626C] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <span>
              {isUploaded
                ? `Your images, with reference answers you confirmed: task ${selectedTaskIndex + 1} of ${tasks.length}.`
                : generated
                ? `Generated and independently checked: ${tasks.length} of ${experiment.requestedTaskCount ?? tasks.length} requested tasks. Task ${selectedTaskIndex + 1} of ${tasks.length}.`
                : `Example: static fixture preview (${selectedTaskIndex + 1} of ${tasks.length}). Not independently generated or verified.`}
            </span>

            {tasks.length > 1 && (
              <div className="flex flex-wrap items-center gap-1.5">
                {tasks.map((task, idx) => (
                  <button
                    key={task.id}
                    type="button"
                    onClick={() => {
                      setSelectedTaskIndex(idx);
                      setShowReferenceAnswer(false);
                    }}
                    className={`rounded px-2.5 py-1 text-xs font-medium transition-colors motion-reduce:transition-none ${
                      idx === selectedTaskIndex
                        ? "bg-[#4779A8] text-white"
                        : "border border-[#D9D5CD] bg-[#F7F5F0] text-[#252A30] hover:bg-[#ECE8DF]"
                    }`}
                  >
                    {generated ? "Task" : "Example"} {idx + 1}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-7 space-y-2">
              <div className="flex items-center justify-between px-1">
                <h2 className="text-sm font-semibold text-[#252A30]">
                  {activeTask.title}
                </h2>
                <span className="text-xs font-mono text-[#5A626C]">
                  Task ID: {activeTask.id}
                </span>
              </div>
              <TaskImage task={activeTask} />
            </div>

            <div className="lg:col-span-5 space-y-4">
              <section className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-5 shadow-[0_1px_2px_rgba(37,42,48,0.04)] space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-xs font-semibold uppercase tracking-wide text-[#5A626C]">
                    Prompt question
                  </h2>
                  <span className="text-xs text-[#5A626C]">
                    {isUploaded ? "Your question" : DIFFICULTY_META[activeTask.difficulty].label}
                  </span>
                </div>
                <p className="text-base font-medium leading-relaxed text-[#252A30]">
                  {activeTask.question}
                </p>
                {activeTask.assumptions && (
                  <p className="text-sm text-[#4A525C]">
                    {activeTask.assumptions}
                  </p>
                )}
                <p className="text-xs text-[#5A626C]">
                  Evaluation uses the clean diagram, question, and assumptions.
                </p>
              </section>

              <section className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] shadow-[0_1px_2px_rgba(37,42,48,0.04)] overflow-hidden">
                <button
                  type="button"
                  onClick={() => setShowReferenceAnswer((prev) => !prev)}
                  aria-expanded={showReferenceAnswer}
                  aria-controls="reference-answer-panel"
                  className="w-full px-5 py-3.5 flex items-center justify-between text-left hover:bg-[#F7F5F0]/60 transition-colors motion-reduce:transition-none"
                >
                  <div>
                    <span className="text-sm font-medium text-[#252A30] block">
                      Reference answer
                    </span>
                    <span className="text-xs text-[#5A626C]">
                      {showReferenceAnswer
                        ? "Click to hide answer and path overlay"
                        : "Hidden by default — click to inspect"}
                    </span>
                  </div>
                  <svg
                    width="16"
                    height="16"
                    viewBox="0 0 16 16"
                    fill="none"
                    stroke="#5A626C"
                    strokeWidth="1.6"
                    aria-hidden="true"
                    className={`transition-transform motion-reduce:transition-none ${
                      showReferenceAnswer ? "rotate-180" : ""
                    }`}
                  >
                    <path
                      d="M4 6l4 4 4-4"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </button>

                {showReferenceAnswer && (
                  <div
                    id="reference-answer-panel"
                    className="border-t border-[#E4E1DB] px-5 py-4 space-y-3 bg-[#FCFBF8]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium uppercase tracking-wide text-[#5A626C]">
                        Expected answer
                      </span>
                      <StatusBadge
                        label={
                          activeTask.verificationStatus === "human-verified" ? "Human-verified" : generated ? "Independently checked" : "Fixture answer"
                        }
                        tone="info"
                      />
                    </div>
                    <p className="text-sm font-semibold text-[#2A537A] bg-[#E8F1FA]/70 border border-[#C7DBEE] rounded px-3 py-2">
                      {activeTask.referenceAnswer}
                    </p>
                    <TaskImage task={activeTask} explanation />
                    <VerificationEvidence task={activeTask} />
                    <div className="space-y-1">
                      <p className="text-xs font-medium text-[#252A30]">
                        Explanation
                      </p>
                      <p className="text-xs text-[#4A525C] leading-relaxed">
                        {activeTask.explanation}
                      </p>
                    </div>
                    {Boolean(activeTask.misconceptionAnswers?.length) && (
                      <div className="space-y-1 text-xs text-[#4A525C]">
                        <p className="font-medium">Possible mistakes</p>
                        <ul className="list-disc space-y-1 pl-4">
                          {activeTask.misconceptionAnswers?.map(
                            ({ label, answer }) => (
                              <li key={label}>
                                {label} gives {answer}.
                              </li>
                            ),
                          )}
                        </ul>
                      </div>
                    )}
                  </div>
                )}
              </section>

              {generated && (
                <EvaluationPanel
                  experimentId={experiment.id}
                  tasks={tasks}
                  taskId={activeTask.id}
                  onInspectTask={id => {
                    const index = tasks.findIndex(task => task.id === id);
                    if (index >= 0) setSelectedTaskIndex(index);
                  }}
                />
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

export function ExperimentDetailView() {
  const params = useParams<{ id: string }>();
  const experimentId = typeof params?.id === "string" ? params.id : "";

  const isClient = useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false,
  );
  const { experiments, storageWarning } = useSyncExternalStore(
    subscribeToExperiments,
    loadSavedExperiments,
    getServerExperimentsSnapshot,
  );

  const fixture = experiments.find((item) => item.id === experimentId) ?? null;
  const remote = useBackend<ExperimentDetail>(
    isClient && !fixture ? `/experiments/${experimentId}` : null,
  );
  const experiment = fixture ?? remote.data?.experiment;
  const tasks = fixture
    ? fixture.taskIds
        .map(getTaskById)
        .filter((item): item is VisualTask => Boolean(item))
    : remote.data?.tasks ?? [];
  useScrollToHash(isClient && Boolean(experiment));

  if (!isClient || (!fixture && remote.loading)) {
    return (
      <div className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-8 text-sm text-[#5A626C]">
        Loading saved experiment and generated tasks...
      </div>
    );
  }

  if (!fixture && remote.error) {
    return (
      <div
        role="alert"
        className="rounded-lg border border-[#E6CEBF] bg-[#FAF1EB] p-6 space-y-3 max-w-xl text-sm text-[#6E3B21]"
      >
        <p>{remote.error}</p>
        <div className="flex items-center gap-3 text-xs font-medium">
          <button
            type="button"
            onClick={remote.retry}
            className="underline underline-offset-2 hover:text-[#252A30]"
          >
            Retry
          </button>
          <span>·</span>
          <Link
            href="/"
            className="underline underline-offset-2 hover:text-[#252A30]"
          >
            Back to overview
          </Link>
        </div>
      </div>
    );
  }

  if (!experiment) {
    return (
      <div className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-8 space-y-4 max-w-xl">
        <h1 className="text-lg font-semibold text-[#252A30]">
          Experiment not found
        </h1>
        <p className="text-sm text-[#5A626C]">
          This experiment ID does not match any built-in sample or locally saved
          preview in this browser.
        </p>
        {storageWarning && (
          <p className="text-xs text-[#854626]">{storageWarning}</p>
        )}
        <div className="flex items-center gap-3">
          <Link
            href="/"
            className="rounded-md bg-[#4779A8] px-4 py-2 text-sm font-medium text-white hover:bg-[#3A668F]"
          >
            Back to overview
          </Link>
          <Link
            href="/experiments/new"
            className="rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-4 py-2 text-sm font-medium text-[#252A30] hover:bg-[#F7F5F0]"
          >
            Create experiment
          </Link>
        </div>
      </div>
    );
  }

  return (
    <ExperimentDetailContent
      key={experiment.id}
      experiment={experiment}
      tasks={tasks}
      onRefresh={remote.refresh}
    />
  );
}
