"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ExperimentDetail } from "@/lib/backend";
import { useBackend } from "@/lib/useBackend";
import { modelLabel } from "@/lib/modelLabels";
import { TaskImage } from "@/components/tasks/TaskImage";
import type { EvaluationRun, NetworkDiagramSpec, VisualTask } from "@/types/ekayantra";
import type { ReproducibilityRecord } from "./ReproducibilityPanel";

const variantNames: Record<string, string> = {
  original: "Original", rearranged: "Rearranged", "essential-failure": "Essential link failure", "backup-failure": "Failed link with surviving backup",
};
const grades: Record<string, string> = { correct: "Correct", incorrect: "Incorrect", unscorable: "Unscorable", error: "Request failed" };

function graphWords(task: VisualTask) {
  const diagram = task.diagram as NetworkDiagramSpec;
  const label = new Map((diagram.nodes ?? []).map(node => [node.id, node.label]));
  const name = (id: string) => label.get(id) ?? id;
  const evidence = task.answerVerification;
  const route = (evidence?.networkx?.path ?? []).map(name);
  const reachable = (evidence?.bfs?.visited ?? []).map(name);
  const failed = diagram.edges?.find(edge => edge.id === task.comparison?.changedLinkId);
  const failedText = failed ? `${name(failed.from)} – ${name(failed.to)}` : undefined;
  const yes = task.referenceAnswer === "Yes";
  let summary: string;
  if (task.comparison?.variant === "backup-failure") {
    summary = `The marked link${failedText ? ` (${failedText})` : ""} is down. The devices are still connected through the highlighted backup route: ${route.join(" → ")}.`;
  } else if (task.comparison?.variant === "essential-failure") {
    summary = `The marked link${failedText ? ` (${failedText})` : ""} is down and no other active route remains. From Computer A the active links reach only: ${reachable.join(", ")}. Server B is not among them.`;
  } else {
    summary = yes ? `Every link is active. A working route is ${route.join(" → ")}.` : "No active route connects the two devices.";
  }
  return { summary, route, reachable, total: diagram.nodes?.length ?? 0 };
}

function source(run: EvaluationRun) {
  if (run.model.startsWith("mock/") || run.provider?.toLowerCase().includes("mock")) return "Mock provider (test data)";
  if (run.model.startsWith("local/")) return "Real saved run · local model";
  return "Real saved run";
}

export function TaskEvidence() {
  const { id, taskId } = useParams<{ id: string; taskId: string }>();
  const detail = useBackend<ExperimentDetail>(`/experiments/${id}`);
  const history = useBackend<EvaluationRun[]>(`/experiments/${id}/evaluations`);
  const repro = useBackend<{ latest: ReproducibilityRecord | null }>(`/experiments/${id}/reproducibility`);
  const [revealed, setRevealed] = useState(false);
  if (detail.loading || history.loading) return <p role="status">Loading saved evidence…</p>;
  if (detail.error || history.error) return <div role="alert"><p>{detail.error || history.error}</p>
    <button className="choice" onClick={() => { detail.retry(); history.retry(); }}>Reload evidence</button></div>;
  const experiment = detail.data!.experiment;
  const task = detail.data!.tasks.find(t => t.id === taskId);
  if (!task) return <p>This task is not in the saved benchmark. <Link href={`/experiments/${id}`}>Open the benchmark</Link></p>;
  const evidence = task.answerVerification;
  const words = graphWords(task);
  const runs = history.data ?? [];
  const reproRow = repro.data?.latest?.tasks.find(row => row.taskId === task.id);
  const variant = task.comparison?.variant ?? "";

  return <div className="review-page space-y-6">
    <Link className="enlarge" href={`/experiments/${id}#diagrams`}>← Back to the benchmark</Link>
    <header>
      <p className="section-label">{experiment.name} · Set {(task.comparison?.setIndex ?? 0) + 1} · {variantNames[variant] ?? variant}</p>
      <h1>{task.title}</h1>
      <p className="mt-1 text-sm font-mono break-all">Task {task.id}</p>
    </header>

    <div className="evidence-steps">
      <section className="panel space-y-3" aria-labelledby="clean-input">
        <h2 id="clean-input">1. Clean input — exactly what the model received</h2>
        <div className="evidence-grid">
          <TaskImage task={task} />
          <div className="space-y-2">
            <p className="text-lg font-semibold">{task.question}</p>
            <p className="text-sm">{task.assumptions}</p>
            <p className="text-sm">The legend in the image marks active links as solid and failed links as dashed with a cross. The proof image,
              graph data and reference answer are never sent to the model.</p>
            <p className="text-sm font-mono break-all">SHA-256 {task.imageSha256}</p>
          </div>
        </div>
      </section>

      <section className="panel space-y-3" aria-labelledby="reference">
        <div className="page-heading"><h2 id="reference">2. Verified reference</h2>
          <button type="button" className="primary-action" aria-expanded={revealed} onClick={() => setRevealed(!revealed)}>
            {revealed ? "Hide the answer" : "Reveal the answer"}</button></div>
        {!revealed ? <p>Try the question yourself first, then reveal the verified answer and its proof.</p> :
          <div className="evidence-grid">
            <TaskImage task={task} explanation />
            <div className="space-y-2">
              <p className="text-2xl font-semibold">Verified answer — {task.referenceAnswer}</p>
              <p>{words.summary}</p>
              <p className="text-sm">{task.explanation}</p>
            </div>
          </div>}
      </section>

      <section className="panel space-y-3" aria-labelledby="method">
        <h2 id="method">3. How the answer was established and checked</h2>
        {evidence ? <>
          <div className="evidence-grid">
            <div className="review-observation"><h3 className="font-semibold">Primary solver · {evidence.primaryLabel ?? "NetworkX"}</h3>
              <p>Reachable: <strong>{evidence.networkx?.reachable ? "Yes" : "No"}</strong></p>
              {words.route.length > 0 && <p>Shortest active route: {words.route.join(" → ")}</p>}</div>
            <div className="review-observation"><h3 className="font-semibold">Independent check · {evidence.independentLabel ?? "Breadth-first search"}</h3>
              <p>Reachable: <strong>{evidence.bfs?.reachable ? "Yes" : "No"}</strong></p>
              <p>Visited {words.reachable.length} of {words.total} devices from Computer A along active links.</p></div>
          </div>
          <p>{evidence.agreed
            ? `Both implementations agree (${evidence.primaryAnswer ?? task.referenceAnswer}). A disagreement would have stopped this task from being saved as verified.`
            : "The two implementations disagree, so this task is not treated as verified."}</p>
          <p className="text-sm">Status: <strong>{task.verificationStatus === "verified" ? "Independently verified" : task.verificationStatus}</strong>
            {evidence.checkerVersion && <> · checker {evidence.checkerVersion}</>} · graph SHA-256 <span className="font-mono break-all">{evidence.graphSha256}</span></p>
        </> : <p>No stored verification evidence for this task.</p>}
      </section>

      <section className="panel space-y-3" aria-labelledby="replies">
        <h2 id="replies">4. Model replies on this exact image</h2>
        {runs.length === 0 ? <p>No saved model runs for this benchmark.</p> :
          <div className="table-scroll"><table className="score-table">
            <thead><tr><th scope="col">Model</th><th scope="col">Raw reply</th><th scope="col">Parsed</th><th scope="col">Grade</th><th scope="col">Image sent</th></tr></thead>
            <tbody>{runs.map(run => {
              const result = run.results.find(item => item.taskId === task.id);
              const sameImage = result?.imageSha256 ? result.imageSha256 === task.imageSha256 : undefined;
              return <tr key={run.id}>
                <th scope="row">{modelLabel(run.model)}<small>{run.model}</small><small>{source(run)} · {run.provider}</small>
                  <small>Run of {new Date(run.createdAt).toLocaleDateString()} · {run.results.length}/{run.taskCount} attempted</small>
                  <Link className="enlarge" href={`/experiments/${id}/review/${run.id}/${task.id}`}>Full review</Link></th>
                <td><span className="font-mono text-sm break-all">{result ? (result.rawResponse ?? result.error ?? "—") : "No reply"}</span>
                  {result?.modelInputPrompt && <details><summary className="text-xs">Prompt sent</summary><pre className="review-raw">{result.modelInputPrompt}</pre></details>}</td>
                <td>{result?.parsedAnswer ?? "—"}</td>
                <td data-grade={result?.status}>{result ? grades[result.status] ?? result.status : "Missing"}</td>
                <td>{!result ? "No request reached this task" : sameImage === undefined ? "Hash not recorded (legacy run)" : sameImage ? "Same clean PNG" : "Different image"}</td>
              </tr>;
            })}</tbody>
          </table></div>}
      </section>

      <section className="panel space-y-3" aria-labelledby="provenance">
        <h2 id="provenance">5. Provenance</h2>
        <dl className="run-detail-list">
          <dt>Benchmark</dt><dd><Link className="enlarge" href={`/experiments/${id}`}>{experiment.name}</Link> <span className="font-mono">{experiment.id}</span></dd>
          <dt>Set · variant</dt><dd>Set {(task.comparison?.setIndex ?? 0) + 1} · {variantNames[variant] ?? variant}</dd>
          <dt>Benchmark seed</dt><dd className="font-mono">{experiment.seed}</dd>
          <dt>Set seed</dt><dd className="font-mono break-all">{task.comparison?.setSeed ?? "Not recorded"}</dd>
          <dt>Generator version</dt><dd className="font-mono">{task.generatorVersion ?? experiment.generatorVersion ?? "Not recorded"}</dd>
          <dt>Clean image SHA-256</dt><dd className="font-mono break-all">{task.imageSha256}</dd>
          <dt>Reproducibility</dt><dd>{reproRow ? `${reproRow.result} in the check of ${new Date(repro.data!.latest!.finishedAt).toLocaleString()}` : "Not yet checked"}</dd>
        </dl>
      </section>
    </div>
  </div>;
}
