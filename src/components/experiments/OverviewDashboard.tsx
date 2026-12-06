"use client";

import { experimentName } from "@/lib/experimentName";
import React, { useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { IMAGE_FAMILIES, SAMPLE_TASKS } from "@/data/fixtures";
import { BenchmarkOverview } from "./BenchmarkOverview";
import { WorkspaceTour } from "./WorkspaceTour";
import { FindingsCard } from "./FindingsCard";
import { PipelineStrip } from "./PipelineStrip";
import { StatsStrip } from "./StatsStrip";
import benchmark from "../../../benchmarks/controlled-network-benchmark-v1.json";
import { NetworkDiagram } from "@/components/diagram/NetworkDiagram";
import type { NetworkDiagramSpec } from "@/types/ekayantra";
import {
  clearCorruptOrSavedExperiments,
  deleteLocalExperiment,
  getServerExperimentsSnapshot,
  loadSavedExperiments,
  subscribeToExperiments,
} from "@/lib/storage";
import { useBackend } from "@/lib/useBackend";
import {
  ExperimentRecord,
  ImageFamilyId,
  VisualTask,
} from "@/types/ekayantra";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { Select } from "@/components/ui/Select";
function getFamilyLabel(familyId: ExperimentRecord["family"]): string {
  return (
    IMAGE_FAMILIES.find((item) => item.id === familyId)?.label ?? familyId
  );
}

export function OverviewDashboard() {
  const { experiments: previews, storageWarning } = useSyncExternalStore(
    subscribeToExperiments,
    loadSavedExperiments,
    getServerExperimentsSnapshot,
  );
  const remote = useBackend<ExperimentRecord[]>("/experiments");
  const remoteTasks = useBackend<VisualTask[]>("/tasks");

  const [selectedFamily, setSelectedFamily] = useState<"all" | ImageFamilyId>(
    "all",
  );

  const [dismissedWarning, setDismissedWarning] = useState(false);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  const experiments = [...(remote.data ?? []), ...previews];
  const generatedExperiments = remote.data ?? [];
  const generatedTasks = remoteTasks.data ?? [];

  const activeFamilyCard =
    selectedFamily === "all"
      ? IMAGE_FAMILIES[0]
      : (IMAGE_FAMILIES.find((f) => f.id === selectedFamily) ??
        IMAGE_FAMILIES[0]);

  const { configuration, fingerprint } = benchmark;
  const controlled = generatedExperiments.filter(experiment =>
    experiment.mode === configuration.mode && experiment.seed === configuration.seed &&
    experiment.generatorVersion === fingerprint.generatorVersion
  );
  const matching = controlled.map(experiment => ({
    experiment,
    tasks: generatedTasks.filter(task => task.experimentId === experiment.id),
  })).filter(({ tasks }) => {
    if (tasks.length !== fingerprint.tasks.length) return false;
    const tasksByVariant = new Map(tasks.map(task => [
      `${task.comparison?.setIndex}/${task.comparison?.variant}`, task,
    ]));
    return fingerprint.tasks.every(entry => {
      const task = tasksByVariant.get(`${entry.setIndex}/${entry.variant}`);
      return task?.imageSha256 === entry.imageSha256 && task.question === entry.question;
    });
  });
  const featured = matching.find(({ experiment }) => experiment.evaluationStatus === "evaluated") ?? matching[0];
  // The hosted benchmark carries the hosted model runs the pipeline's last step reports.
  const pipelineItem = matching.find(({ experiment }) => experiment.id === "50f397ee07034b9b922d8d6743ef76b2") ?? featured;
  const covers = new Map(generatedTasks.map(task => [task.experimentId, task]));
  const [limit, setLimit] = useState(8);
  const handleDeleteLocal = (id: string, name: string) => {
    deleteLocalExperiment(id);
    setStatusNotice(`Removed local preview "${name}".`);
  };

  const handleResetStorage = () => {
    clearCorruptOrSavedExperiments();
    setDismissedWarning(false);
    setStatusNotice("Cleared saved browser previews.");
  };

  const activeBanner =
    statusNotice ?? (!dismissedWarning ? storageWarning : null);

  const filteredExperiments =
    selectedFamily === "all"
      ? experiments
      : experiments.filter((exp) => exp.family === selectedFamily);

  return (
    <div className="space-y-6">
      <BenchmarkOverview experiment={featured?.experiment} tasks={featured?.tasks ?? []}
        library={generatedTasks} loading={remote.loading || remoteTasks.loading}
        unavailable={Boolean(remote.error || remoteTasks.error)}
        tour={<WorkspaceTour />}>
        <StatsStrip loading={remote.loading || remoteTasks.loading}
          taskCount={remoteTasks.data?.length} experimentCount={remote.data?.length}
          benchmarkTasks={featured?.tasks ?? []} />
        {pipelineItem ? <PipelineStrip experiment={pipelineItem.experiment} tasks={pipelineItem.tasks} />
          : (remote.loading || remoteTasks.loading) && <p className="panel" role="status">Loading the pipeline: generate → reproduce → verify → evaluate…</p>}
        <FindingsCard />
      </BenchmarkOverview>
      <div className="space-y-4">
        {remoteTasks.error && (
          <div role="alert" className="analytics-card flex flex-wrap items-center justify-between gap-3">
            <span>{remoteTasks.error}</span>
            <button type="button" className="choice" onClick={remoteTasks.retry}>Retry loading task previews</button>
          </div>
        )}
        {remote.loading && (
          <p
            role="status"
            className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] px-4 py-2.5 text-xs text-[#5A626C]"
          >
            Loading generated experiments...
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
              className="text-xs font-medium underline underline-offset-2 shrink-0 hover:text-[#181B20]"
            >
              Retry
            </button>
          </div>
        )}
        {activeBanner && (
          <div
            role="status"
            className="rounded-lg border border-[#E6CEBF] bg-[#FAF1EB] px-4 py-3 text-sm text-[#6E3B21] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2"
          >
            <span>{activeBanner}</span>
            <div className="flex items-center gap-3 shrink-0">
              {storageWarning && (
                <button
                  type="button"
                  onClick={handleResetStorage}
                  className="text-xs font-medium underline underline-offset-2 hover:text-[#181B20]"
                >
                  Reset local previews
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setStatusNotice(null);
                  setDismissedWarning(true);
                }}
                className="text-xs font-medium text-[#5A626C] hover:text-[#181B20]"
              >
                Dismiss
              </button>
            </div>
          </div>
        )}

        <section id="experiments" tabIndex={-1} aria-label="Experiment gallery" className="experiment-gallery">
          <header className="gallery-heading"><h2>Recent experiments</h2>
            <label className="form-field"><span className="sr-only">Filter experiments by family</span><Select aria-label="Filter experiments by family" value={selectedFamily} onChange={e=>{setSelectedFamily(e.target.value as typeof selectedFamily);setLimit(8);}}><option value="all">All families</option>{IMAGE_FAMILIES.map(f=><option key={f.id} value={f.id}>{f.label}</option>)}</Select></label>
          </header>
          {filteredExperiments.length === 0 ? (
            <div className="px-6 py-12 text-center space-y-3">
              <p className="text-sm font-medium text-[#181B20]">
                No experiments in this family yet
              </p>
              <p className="text-xs text-[#5A626C]">
                Generate a verified batch for {activeFamilyCard.label} in one
                click.
              </p>
              <Link
                href={`/experiments/new?family=${activeFamilyCard.id}`}
                className="inline-flex items-center rounded-lg bg-[#181B20] px-4 py-2 text-xs font-medium text-white hover:bg-[#2C313A]"
              >
                Create {activeFamilyCard.label.toLowerCase()} batch
              </Link>
            </div>
          ) : (
            <div className="experiment-shelf">
              {filteredExperiments.slice(0,limit).map(experiment => {
                const task = covers.get(experiment.id) ?? SAMPLE_TASKS.find(t=>experiment.taskIds.includes(t.id));
                const status = experiment.origin !== "generated" ? (experiment.origin === "local-preview" ? "Local preview" : "Fixture") :
                  experiment.verificationStatus === "needs-review" ? "Needs review" : experiment.verificationStatus === "human-verified" ? "Human-verified" : "Verified";
                return <article className="specimen" key={experiment.id}>
                  <Link href={"/experiments/"+experiment.id}>
                    <div className="specimen-cover" data-family={experiment.family}>
                      {task?.questionImage ? (
                        /* eslint-disable-next-line @next/next/no-img-element */
                        <img src={task.questionImage} alt="" loading="lazy"/>
                      ) : task && Array.isArray(task.diagram.nodes) ? <NetworkDiagram diagram={task.diagram as NetworkDiagramSpec} title={task.title}/> : <span>Preview unavailable</span>}
                    </div>
                    <div className="specimen-info"><small>{getFamilyLabel(experiment.family)} · {experiment.taskCount} {experiment.taskCount===1?"task":"tasks"}</small>
                    <h3>{experimentName(experiment.name)}</h3>
                    <div><StatusBadge label={status} tone={status==="Needs review"?"warning":"neutral"}/><span>{experiment.evaluationStatus==="evaluated"?"Evaluated":"Not evaluated"}</span></div></div>
                  </Link>
                  {experiment.origin==="local-preview" && <button className="choice" onClick={()=>handleDeleteLocal(experiment.id,experiment.name)}>Remove local preview</button>}
                </article>;
              })}
            </div>
          )}
          {filteredExperiments.length > limit && <button className="choice" onClick={()=>setLimit(limit+8)}>Show more experiments</button>}
        </section>
      </div>
    </div>
  );
}
