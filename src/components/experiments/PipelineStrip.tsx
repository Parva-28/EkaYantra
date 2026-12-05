"use client";
import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/backend";
import { useBackend } from "@/lib/useBackend";
import { modelLabel } from "@/lib/modelLabels";
import { Icon } from "@/components/ui/Icon";
import type { EvaluationRun, ExperimentRecord, VisualTask } from "@/types/ekayantra";
import { pixelsMatched, type ReproducibilityRecord } from "./ReproducibilityPanel";

type StepState = "done" | "pending" | "fail";

function bestRuns(runs: EvaluationRun[]) {
  const seen = new Map<string, EvaluationRun>();
  for (const run of runs) {
    const graded = run.summary.correct + run.summary.incorrect;
    if (graded === 0 || run.model.startsWith("mock/")) continue;
    if (!seen.has(run.model)) seen.set(run.model, run); // runs arrive newest first
  }
  return [...seen.values()].slice(0, 3);
}

function ungraded({ unscorable, error }: EvaluationRun["summary"]) {
  return [unscorable ? `${unscorable} unscorable` : "", error ? `${error} failed request${error === 1 ? "" : "s"}` : ""]
    .filter(Boolean).join(", ");
}

export function PipelineStrip({ experiment, tasks }: { experiment: ExperimentRecord; tasks: VisualTask[] }) {
  const path = `/experiments/${experiment.id}`;
  const repro = useBackend<{ latest: ReproducibilityRecord | null }>(`${path}/reproducibility`);
  const runs = useBackend<EvaluationRun[]>(`${path}/evaluations`);
  const [fresh, setFresh] = useState<ReproducibilityRecord | null>(null);
  const [running, setRunning] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const check = fresh ?? repro.data?.latest ?? null;
  const agreed = tasks.filter(task => task.answerVerification?.agreed && task.answerVerification.networkx && task.answerVerification.bfs).length;
  const shown = bestRuns(runs.data ?? []);
  const sets = experiment.comparisonSetCount;
  const example = tasks.find(task => task.comparison?.variant === "backup-failure") ?? tasks[0];

  async function reproduce() {
    if (running) return;
    setRunning(true);
    setProblem(null);
    try {
      const body = await api<{ latest: ReproducibilityRecord }>(`${path}/reproducibility`, { method: "POST" });
      setFresh(body.latest);
    } catch (error) {
      setProblem(error instanceof Error ? error.message : "Verification could not run.");
    } finally {
      setRunning(false);
    }
  }

  const reproState: StepState = !check ? "pending" : check.status === "verified" ? "done" : "fail";
  const verifyState: StepState = tasks.length > 0 && agreed === tasks.length ? "done" : "fail";
  const c = check?.counts;

  return <section className="panel space-y-3" aria-labelledby="pipeline-heading">
    <div className="page-heading">
      <div><p className="section-label">The pipeline</p>
        <h2 id="pipeline-heading" className="text-xl font-semibold">Generate → Reproduce → Verify → Evaluate</h2></div>
      <Link className="secondary-action" href={path}>Open the benchmark</Link>
    </div>
    <ol className="pipeline">
      <li data-state="done">
        <span className="step-icon"><Icon name="generate" /></span><span className="step-no">Step 1</span><h3>Generate</h3>
        <strong>{tasks.length} diagrams{sets ? ` · ${sets} sets` : ""}</strong>
        <p>Synthetic networks from seed <code>{experiment.seed}</code>: original, rearranged, essential failure and surviving backup.</p>
        <Link className="enlarge" href={`${path}#diagrams`}>See the diagrams →</Link>
      </li>
      <li data-state={reproState}>
        <span className="step-icon"><Icon name="reproduce" /></span><span className="step-no">Step 2</span><h3>Reproduce</h3>
        <strong>{!check || !c ? "Not checked yet" : check.status === "verified"
          ? `${pixelsMatched(c)} of ${c.expectedTasks} images · ${c.tasksMatched} of ${c.expectedTasks} records match`
          : `Check result: ${check.status}`}</strong>
        {check?.status === "verified" && c && <p>{c.imagesMatched === c.expectedTasks ? "Pixels and PNG file hashes both identical."
          : "Pixels identical. PNG file hashes differ on this system (different compression)."}</p>}
        <p>{check ? `Regenerated from the saved seed. Last run ${new Date(check.finishedAt).toLocaleString()}.` : "Regenerate the frozen set and compare hashes."}</p>
        <button type="button" className="choice" onClick={reproduce} disabled={running} aria-busy={running}>{running ? "Regenerating…" : "Reproduce now"}</button>
        {problem && <p role="alert">{problem}</p>}
        <Link className="enlarge" href={`${path}#reproducibility`}>Compare images and hashes →</Link>
      </li>
      <li data-state={verifyState}>
        <span className="step-icon"><Icon name="verify" /></span><span className="step-no">Step 3</span><h3>Verify</h3>
        <strong>{agreed} of {tasks.length} answers confirmed twice</strong>
        <p>NetworkX and a separate breadth-first search must agree before a task is saved. Models never see the answer.</p>
        {example && <Link className="enlarge" href={`${path}/tasks/${example.id}`}>Inspect one task’s evidence →</Link>}
      </li>
      <li data-state={shown.length ? "done" : "pending"}>
        <span className="step-icon"><Icon name="evaluate" /></span><span className="step-no">Step 4</span><h3>Evaluate</h3>
        {shown.length === 0 ? <strong>{runs.loading ? "Loading saved runs…" : "No graded runs yet"}</strong> :
          shown.map(run => <strong key={run.id}>{modelLabel(run.model)} · {run.summary.correct}/{run.summary.correct + run.summary.incorrect} correct
            {run.metrics?.failurePair?.scored ? ` · ${run.metrics.failurePair.passed}/${run.metrics.failurePair.scored} pairs` : ""}
            {ungraded(run.summary) && <small> · {ungraded(run.summary)}</small>}</strong>)}
        <p>Each model gets only the clean image and question. Replies are graded against the verified answer. A pair passes only when both failed-link versions of a set are right.</p>
        <Link className="enlarge" href={`${path}#scores`}>Compare saved runs →</Link>
      </li>
    </ol>
  </section>;
}
