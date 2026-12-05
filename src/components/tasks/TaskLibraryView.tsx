"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  DIFFICULTY_META,
  IMAGE_FAMILIES,
  QUESTION_TYPE_META,
  SAMPLE_TASKS,
} from "@/data/fixtures";
import {
  DifficultyLevel,
  ImageFamilyId,
  QuestionType,
  VerificationStatus,
  VisualTask,
} from "@/types/ekayantra";
import { ImageImport } from "@/components/experiments/ImageImport";
import { TaskImage, VerificationEvidence } from "@/components/tasks/TaskImage";
import { useBackend } from "@/lib/useBackend";
import { StatusBadge } from "@/components/ui/StatusBadge";

function getVerificationBadge(status: VerificationStatus): {
  label: string;
  tone: "info" | "neutral" | "warning";
} {
  switch (status) {
    case "verified":
      return { label: "Generated · verified", tone: "info" };
    case "unverified":
      return { label: "Unverified", tone: "warning" };
    case "needs-review":
      return { label: "Needs review", tone: "warning" };
    case "human-verified":
      return { label: "Human-verified", tone: "info" };
    case "fixture":
    default:
      return { label: "Example · fixture", tone: "neutral" };
  }
}

function getFamilyLabel(familyId: ImageFamilyId): string {
  return (
    IMAGE_FAMILIES.find((item) => item.id === familyId)?.label ?? familyId
  );
}

export function TaskLibraryView() {
  const remote = useBackend<VisualTask[]>("/tasks");
  const [searchQuery, setSearchQuery] = useState("");
  const familyParam = useSearchParams().get("family");
  const [familyFilter, setFamilyFilter] = useState<"all" | ImageFamilyId>(
    () => IMAGE_FAMILIES.find(({id}) => id === familyParam)?.id ?? "all",
  );
  const [typeFilter, setTypeFilter] = useState<"all" | QuestionType>("all");
  const [difficultyFilter, setDifficultyFilter] = useState<
    "all" | DifficultyLevel
  >("all");
  const [statusFilter, setStatusFilter] = useState<"all" | VerificationStatus>(
    "all",
  );

  const [selectedTaskId, setSelectedTaskId] = useState<string>(
    "",
  );
  const [showAnswerInInspector, setShowAnswerInInspector] = useState(false);

  const filteredTasks = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return [...(remote.data ?? []), ...SAMPLE_TASKS].filter((task) => {
      if (familyFilter !== "all" && task.family !== familyFilter) {
        return false;
      }
      if (typeFilter !== "all" && task.questionType !== typeFilter) {
        return false;
      }
      if (difficultyFilter !== "all" && task.difficulty !== difficultyFilter) {
        return false;
      }
      if (
        statusFilter !== "all" &&
        task.verificationStatus !== statusFilter
      ) {
        return false;
      }
      if (!q) return true;

      const diagramNodes = (
        task.diagram as { nodes?: Array<{ label?: string }> } | undefined
      )?.nodes;
      const nodeLabels = Array.isArray(diagramNodes)
        ? diagramNodes.map((node) => node.label ?? "")
        : [];

      const haystack = [
        task.title,
        task.question,
        task.referenceAnswer,
        task.explanation,
        task.family,
        task.questionType,
        ...nodeLabels,
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [
    searchQuery,
    familyFilter,
    typeFilter,
    difficultyFilter,
    statusFilter,
    remote.data,
  ]);

  const selectedTask: VisualTask | undefined =
    filteredTasks.find((t) => t.id === selectedTaskId) ??
    filteredTasks[0] ??
    undefined;

  const handleSelectTask = (taskId: string) => {
    setSelectedTaskId(taskId);
    setShowAnswerInInspector(false);
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <section className="page-heading">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight text-[#252A30]">
            Task library
          </h1>
          <p className="text-sm text-[#5A626C]">
            Browse saved tasks and inspect the image, question, and verification evidence.
          </p>
        </div>
        <a
          href="#external-image-upload"
          className="secondary-action"
        >
          Upload images
        </a>
      </section>

      {remote.loading && (
        <p
          role="status"
          className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] px-4 py-2.5 text-xs text-[#5A626C]"
        >
          Loading generated tasks...
        </p>
      )}
      {remote.error && (
        <div
          role="alert"
          className="rounded-lg border border-[#E6CEBF] bg-[#FAF1EB] px-4 py-3 text-sm text-[#6E3B21] flex items-center justify-between gap-3"
        >
          <span>{remote.error}</span>
          <button
            type="button"
            onClick={remote.retry}
            className="text-xs font-medium underline underline-offset-2 shrink-0 hover:text-[#252A30]"
          >
            Retry
          </button>
        </div>
      )}
      <p className="text-xs text-[#5A626C]">
        {remote.data?.length ?? 0} generated tasks · {SAMPLE_TASKS.length}{" "}
        fixture examples
      </p>

      {/* Search & Filters */}
      <section
        aria-label="Filter tasks"
        className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-4 shadow-[0_1px_2px_rgba(37,42,48,0.04)] grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3"
      >
        <div className="space-y-1">
          <label
            htmlFor="task-search"
            className="block text-xs font-medium text-[#5A626C]"
          >
            Search
          </label>
          <input
            id="task-search"
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Title, question, or label..."
            className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-1.5 text-sm text-[#252A30] placeholder:text-[#868E98]"
          />
        </div>

        <div className="space-y-1">
          <label
            htmlFor="filter-family"
            className="block text-xs font-medium text-[#5A626C]"
          >
            Image family
          </label>
          <select
            id="filter-family"
            value={familyFilter}
            onChange={(e) =>
              setFamilyFilter(e.target.value as "all" | ImageFamilyId)
            }
            className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-1.5 text-sm text-[#252A30]"
          >
            <option value="all">All families</option>
            {IMAGE_FAMILIES.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1">
          <label
            htmlFor="filter-type"
            className="block text-xs font-medium text-[#5A626C]"
          >
            Question type
          </label>
          <select
            id="filter-type"
            value={typeFilter}
            onChange={(e) =>
              setTypeFilter(e.target.value as "all" | QuestionType)
            }
            className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-1.5 text-sm text-[#252A30]"
          >
            <option value="all">All question types</option>
            {(Object.keys(QUESTION_TYPE_META) as QuestionType[]).map((key) => (
              <option key={key} value={key}>
                {QUESTION_TYPE_META[key].label}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1">
          <label
            htmlFor="filter-difficulty"
            className="block text-xs font-medium text-[#5A626C]"
          >
            Difficulty
          </label>
          <select
            id="filter-difficulty"
            value={difficultyFilter}
            onChange={(e) =>
              setDifficultyFilter(e.target.value as "all" | DifficultyLevel)
            }
            className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-1.5 text-sm text-[#252A30]"
          >
            <option value="all">All difficulties</option>
            {(Object.keys(DIFFICULTY_META) as DifficultyLevel[]).map((key) => (
              <option key={key} value={key}>
                {DIFFICULTY_META[key].label}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1">
          <label
            htmlFor="filter-status"
            className="block text-xs font-medium text-[#5A626C]"
          >
            Verification status
          </label>
          <select
            id="filter-status"
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(e.target.value as "all" | VerificationStatus)
            }
            className="w-full rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-1.5 text-sm text-[#252A30]"
          >
            <option value="all">All statuses</option>
            <option value="verified">Generated · verified</option>
            <option value="needs-review">Needs review</option>
            <option value="human-verified">Human-verified</option>
            <option value="fixture">Example · fixture</option>
            <option value="unverified">Unverified</option>
          </select>
        </div>
      </section>

      {/* Task list + Inspector */}
      {filteredTasks.length === 0 ? (
        <div className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-8 text-center space-y-2">
          <p className="text-sm font-medium text-[#252A30]">
            No matching tasks found
          </p>
          <p className="text-xs text-[#5A626C]">
            {statusFilter === "verified"
              ? "No generated verified tasks match these filters yet. Use Create experiment to generate a batch."
              : "Try clearing one of your search or filter selections."}
          </p>
          <button
            type="button"
            onClick={() => {
              setSearchQuery("");
              setFamilyFilter("all");
              setTypeFilter("all");
              setDifficultyFilter("all");
              setStatusFilter("all");
            }}
            className="mt-2 inline-flex items-center rounded-md border border-[#D9D5CD] bg-[#F7F5F0] px-3 py-1.5 text-xs font-medium text-[#252A30] hover:bg-[#ECE8DF]"
          >
            Reset filters
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Task list */}
          <div className="lg:col-span-5 space-y-2.5 max-h-[360px] lg:max-h-[680px] overflow-y-auto pr-1">
            {filteredTasks.map((task) => {
              const isSelected = selectedTask?.id === task.id;
              const badge = getVerificationBadge(task.verificationStatus);
              return (
                <button
                  key={task.id}
                  type="button"
                  onClick={() => handleSelectTask(task.id)}
                  aria-pressed={isSelected}
                  className={`w-full text-left rounded-lg border p-4 transition-colors motion-reduce:transition-none ${
                    isSelected
                      ? "border-[#4779A8] bg-[#E8F1FA]/55"
                      : "border-[#E4E1DB] bg-[#FFFEFB] hover:border-[#C5CDD6]"
                  }`}
                >
                  {task.questionImage && (
                    /* eslint-disable-next-line @next/next/no-img-element */
                    <img className="library-thumb" src={task.questionImage} alt="" loading="lazy"/>
                  )}
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-sm font-semibold text-[#252A30]">
                      {task.title}
                    </span>
                    <StatusBadge label={badge.label} tone={badge.tone} />
                  </div>
                  <p className="mt-1.5 text-xs text-[#4A525C] line-clamp-2">
                    {task.question || "Question pending review"}
                  </p>
                  <div className="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] text-[#5A626C]">
                    <span>{getFamilyLabel(task.family)}</span>
                    <span>·</span>
                    <span>{QUESTION_TYPE_META[task.questionType].label}</span>
                    {task.questionType !== "described-scene" && <>
                    <span>·</span>
                    <span>{DIFFICULTY_META[task.difficulty].label}</span>
                    <span>·</span>
                    <span className="font-mono">{task.seed}</span>
                    </>}
                  </div>
                </button>
              );
            })}
          </div>

          {/* Task inspector */}
          {selectedTask && (
            <div className="panel lg:col-span-7 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-[#252A30]">
                    {selectedTask.title}
                  </h2>
                  <p className="text-xs text-[#5A626C]">
                    {getFamilyLabel(selectedTask.family)} ·{" "}
                    {QUESTION_TYPE_META[selectedTask.questionType].label}
                    {selectedTask.source && <> · {selectedTask.source}</>}
                    {selectedTask.questionType !== "described-scene" && !selectedTask.source && <>
                      {" · "}{DIFFICULTY_META[selectedTask.difficulty].label} · Seed{" "}
                      <code className="font-mono">{selectedTask.seed}</code>
                    </>}
                  </p>
                </div>
                <StatusBadge
                  {...getVerificationBadge(selectedTask.verificationStatus)}
                />
              </div>

              {selectedTask.experimentId && <Link className="text-sm underline" href={"/experiments/"+selectedTask.experimentId}>Open saved experiment</Link>}
              <TaskImage task={selectedTask} />

              {selectedTask.verificationStatus === "needs-review" ? (
                <Link href={`/experiments/${selectedTask.experimentId}`} className="text-sm font-medium text-[#4779A8] underline">
                  Review scene
                </Link>
              ) : <div className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-5 space-y-4">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-[#5A626C]">
                    Question
                  </p>
                  <p className="mt-1 text-sm font-medium text-[#252A30]">
                    {selectedTask.question}
                  </p>
                  {selectedTask.assumptions && (
                    <p className="mt-2 text-xs text-[#4A525C] leading-relaxed">
                      {selectedTask.assumptions}
                    </p>
                  )}
                </div>

                <div className="pt-3 border-t border-[#E4E1DB]">
                  <button
                    type="button"
                    onClick={() =>
                      setShowAnswerInInspector((prev) => !prev)
                    }
                    aria-expanded={showAnswerInInspector}
                    className="inline-flex items-center gap-2 rounded-md border border-[#D9D5CD] bg-[#F7F5F0] px-3 py-1.5 text-xs font-medium text-[#252A30] hover:bg-[#ECE8DF]"
                  >
                    {showAnswerInInspector
                      ? "Hide reference answer"
                      : "Reveal reference answer"}
                  </button>

                  {showAnswerInInspector && (
                    <div className="mt-3 space-y-3 rounded-md border border-[#C7DBEE] bg-[#E8F1FA]/50 p-3.5">
                      <TaskImage task={selectedTask} explanation />
                      <VerificationEvidence task={selectedTask} />
                      <p className="text-xs font-semibold text-[#2A537A]">
                        Reference answer: {selectedTask.referenceAnswer}
                      </p>
                      <p className="text-xs text-[#4A525C] leading-relaxed">
                        {selectedTask.explanation}
                      </p>
                    </div>
                  )}
                </div>
              </div>}
            </div>
          )}
        </div>
      )}

      <div id="external-image-upload">
        <ImageImport />
      </div>
    </div>
  );
}
