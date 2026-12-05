"use client";

import Link from "next/link";
import { useState } from "react";
import { TaskImage, VerificationEvidence } from "@/components/tasks/TaskImage";
import { modelLabel, savedRunLabel } from "@/lib/modelLabels";
import { ComparisonVariant, EvaluationResult, EvaluationRun, VisualTask } from "@/types/ekayantra";

const variants: [ComparisonVariant, string][] = [
  ["original", "Original"],
  ["rearranged", "Rearranged"],
  ["link-failure", "Link failure"],
];
const controlledVariants: [ComparisonVariant, string][] = [
  ["original", "Original"],
  ["rearranged", "Rearranged"],
  ["essential-failure", "Essential link failure"],
  ["backup-failure", "Backup route survives"],
];
const variantPurpose: Partial<Record<ComparisonVariant, string>> = {
  original: "Can the model identify a working route in the starting diagram?",
  rearranged: "Same links, new positions: does the model follow the links rather than the layout?",
  "essential-failure": "Does the model notice that this failed connection cuts the only route?",
  "backup-failure": "Another link visibly failed: can the model still find the surviving route?",
};
const pairLabels = [
  ["layout", "Layout pair pass rate"],
  ["criticalFailure", "Critical failure pair pass rate"],
  ["backupRoute", "Backup route pair pass rate"],
] as const;
const resultLabels = {
  correct: "Correct",
  incorrect: "Incorrect",
  unscorable: "Unscorable",
  error: "Request failed",
};

function rate(passed: number, total: number) {
  return total ? `${Math.round(passed / total * 100)}%` : "Unavailable";
}

export function RunSummary({ run, showPairs = false }: { run: EvaluationRun; showPairs?: boolean }) {
  if (!run.metrics) return null;
  const { accuracy, pairs } = run.metrics;
  return (
    <div className="space-y-2 text-sm text-[#4A525C]">
      <p><strong>Task accuracy:</strong> {rate(accuracy.correct, accuracy.graded)} ({accuracy.correct}/{accuracy.graded} graded; {accuracy.graded}/{accuracy.eligible} tasks graded)</p>
      <p className="text-xs">
        {accuracy.correct} correct · {accuracy.incorrect} incorrect · {accuracy.unscorable} unscorable · {accuracy.failed} request failed · {accuracy.missing} missing
      </p>
      <p className="text-xs">
        Reported cost: {accuracy.reportedCost === null
          ? "Unavailable"
          : `$${accuracy.reportedCost.toFixed(6)} for ${accuracy.costReportedFor}/${accuracy.eligible} tasks`}
      </p>
      {showPairs && run.metrics.failedLinks && (
        <dl className="space-y-1 border-t border-[#E4E1DB] pt-2">
          {([["all", "All failed links"], ["essential", "Disconnected (No)"], ["backup", "Backup survives (Yes)"]] as const).map(([key, label]) => {
            const row = run.metrics!.failedLinks![key];
            return <div key={key}><dt className="font-medium">{label}</dt>
              <dd>{row.correct}/{row.graded} graded correct · {row.attempted}/{row.eligible} attempted</dd></div>;
          })}
        </dl>
      )}
      {showPairs && (
        <dl className="space-y-1 border-t border-[#E4E1DB] pt-2">
          {pairLabels.map(([key, label]) => {
            const pair = pairs[key];
            return (
              <div key={key} className="text-xs">
                <dt className="font-medium">{label}</dt>
                <dd>{rate(pair.passed, pair.scored)} ({pair.passed}/{pair.scored} passed; {pair.scored}/{pair.eligible} eligible pairs scored)</dd>
              </div>
            );
          })}
        </dl>
      )}
    </div>
  );
}

export function ModelResult({ result, prominent = false }: { result?: EvaluationResult; prominent?: boolean }) {
  const prediction = result?.prediction?.trim();
  const binary = result?.parsedAnswer ?? prediction?.toLowerCase().replace(/\.$/, "");
  const answer = binary === "yes" || binary === "no"
    ? binary.toUpperCase()
    : prediction?.replace(/\*\*([^*\n]+)\*\*|__([^_\n]+)__/g, (_match, bold, emphasis) => bold ?? emphasis);

  return (
    <div className="grid min-w-0 gap-2" data-grade={result?.status}>
      {(prominent || result) && <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        {prominent && <span className="text-xs font-medium text-[#455970]">Model answer</span>}
        {result && <span className="model-grade">{resultLabels[result.status]}</span>}
      </div>}
      {answer && <p className={prominent ? "model-answer model-answer-prominent" : "model-answer"}>
        {answer}
      </p>}
      {result?.error && <p className="text-sm text-[#9E3B2B]">{result.error}</p>}
      {!answer && !result?.error && <p className="text-sm text-[#5A626C]">{result ? "No answer returned" : "Missing response"}</p>}
      {!prominent && result?.matchedMisconceptions?.map((label) => (
        <p key={label} className="text-xs text-[#5A626C]">Possible explanation · {label}</p>
      ))}
    </div>
  );
}

export function NetworkComparisonView({ tasks, runs, inputFingerprint }: {
  tasks: VisualTask[];
  runs: EvaluationRun[];
  inputFingerprint?: string;
}) {
  const title = inputFingerprint ? "Controlled Network Benchmark" : "Network comparison";
  const groups = new Map<number, VisualTask[]>();
  for (const task of tasks) {
    const index = task.comparison?.setIndex;
    if (index === undefined) continue;
    const group = groups.get(index) ?? [];
    group.push(task);
    groups.set(index, group);
  }
  const [selectedSet, setSelectedSet] = useState(0);
  const [proof, setProof] = useState(false);
  const [firstId, setFirstId] = useState("");
  const [secondId, setSecondId] = useState("");
  const first = runs.find((run) => run.id === firstId) ?? runs[0];
  const remaining = runs.filter((run) => run.id !== first?.id);
  const second = secondId === "none" ? undefined : remaining.find((run) => run.id === secondId)
    ?? remaining.find((run) => run.model !== first?.model) ?? remaining[0];
  const selectedRuns = [first, second].filter((run): run is EvaluationRun => Boolean(run));
  const group = groups.get(selectedSet) ?? [];
  const question = group[0]?.question;
  const commonSelect = "w-full rounded-md border border-[#D9D5CD] bg-white px-3 py-2 text-sm";
  const yes = tasks.filter(task => task.referenceAnswer === "Yes").length;
  const failedTasks = tasks.filter(task => task.comparison?.failureType);
  const failedYes = failedTasks.filter(task => task.referenceAnswer === "Yes").length;
  const gradedIds = (run?: EvaluationRun) => new Set((run?.results ?? []).filter(r => r.status === "correct" || r.status === "incorrect").map(r => r.taskId));
  const shared = first && second ? [...gradedIds(first)].filter(taskId => gradedIds(second).has(taskId)) : [];
  const correctOn = (run: EvaluationRun, ids: string[]) => run.results.filter(r => ids.includes(r.taskId) && r.status === "correct").length;

  return (
    <section id="diagrams" className="space-y-5" aria-label={title}>
      <div className="space-y-3 rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-4">
        <div className="bench-tools">
          <div>
            <h2 className="text-lg font-semibold text-[#252A30]">Diagram comparison</h2>
            <p className="text-sm text-[#4A525C]">{question}</p>
          </div>
<div className="bench-actions"><label htmlFor="comparison-set" className="form-field text-xs">
          Comparison set
          <select id="comparison-set" className={commonSelect} value={selectedSet} onChange={(event) => {
            setSelectedSet(Number(event.target.value));
            setProof(false);
          }}>
            {[...groups.keys()].sort((a, b) => a - b).map((index) => <option key={index} value={index}>Set {index + 1} of {groups.size}</option>)}
          </select>
        </label>          <button type="button" aria-expanded={proof} aria-controls="comparison-diagrams"
            className="rounded-md border border-[#C7DBEE] bg-[#E8F1FA] px-4 py-2 text-sm font-medium text-[#2A537A]"
            onClick={() => setProof(!proof)}>
            {proof ? "Hide proof" : "Reveal proof"}
          </button></div></div>

      </div>

      {inputFingerprint && <p className="review-observation text-sm">A failed link can trigger an outage report. A surviving backup route can mean
        the service is still reachable. The two failed-link tasks in each set test whether the model can tell the difference from the diagram.
        Try each one, then use Reveal proof.</p>}
      <div id="comparison-diagrams" className={`grid items-start gap-4 ${inputFingerprint ? "md:grid-cols-2" : "lg:grid-cols-3"}`}>
        {(inputFingerprint ? controlledVariants : variants).map(([variant, label]) => {
          const task = group.find((item) => item.comparison?.variant === variant);
          if (!task) return null;
          return (
            <article key={task.id} className="min-w-0 space-y-3 rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-3">
              <h3 className="font-semibold text-[#252A30]">{label}</h3>
              {inputFingerprint && variantPurpose[variant] && <p className="variant-purpose">{variantPurpose[variant]}</p>}
              <TaskImage task={task} explanation={proof} />
              {task.experimentId && <Link className="enlarge" href={`/experiments/${task.experimentId}/tasks/${task.id}`}>Inspect full evidence →</Link>}
              {proof && (
                <div className="space-y-2 rounded-md bg-[#E8F1FA]/60 p-3 text-sm">
                  <p><strong>Verified answer:</strong> {task.referenceAnswer}</p>
                  <p>{task.explanation}</p>
                  <details><summary>Verification details</summary><VerificationEvidence task={task} /></details>
                </div>
              )}
              {selectedRuns.map((run) => (
                <div key={run.id} className="space-y-1 rounded-md bg-[#F7F5F0] p-2">
                  <p className="break-all text-xs font-medium text-[#5A626C]">{modelLabel(run.model)}</p>
                  <ModelResult result={run.results.find((result) => result.taskId === task.id)} />
                </div>
              ))}
            </article>
          );
        })}
      </div>
      {runs.length > 0 && (
        <section id="scores" aria-label="Compare saved runs" className="panel score-panel grid gap-3 sm:grid-cols-2">
          <h2 className="sm:col-span-2">Evaluation results</h2>
          {["First model run", "Second model run"].map((label, index) => {
            const run = index === 0 ? first : second;
            const options = index === 0 ? runs : remaining;
            return (
              <div key={label} className="min-w-0 space-y-2 rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-4">
                <label className="block text-xs font-medium">
                  {label}
                  <select className={commonSelect} value={run?.id ?? "none"}
                    onChange={(event) => (index === 0 ? setFirstId : setSecondId)(event.target.value)}>
                    {index === 1 && <option value="none">None selected</option>}
                    {options.map((option) => (
                      <option key={option.id} value={option.id}>
                        {savedRunLabel(option.model, runs.length - runs.indexOf(option))}
                      </option>
                    ))}
                  </select>
                </label>

              </div>
            );
          })}
          <div className="score-wrap sm:col-span-2"><table className="score-table">
            <caption>Correct / graded responses. Pairs show passed / scorable / eligible.</caption>
            <thead><tr><th scope="col">Measure</th>{selectedRuns.map(r=><th scope="col" key={r.id}>{modelLabel(r.model)}<small>{r.status}</small></th>)}</tr></thead>
            <tbody>{["Task accuracy","Attempts","Failed-link accuracy","Essential link (No)","Backup route (Yes)","Layout pairs","Essential-link pairs","Backup-route pairs"].map((label,i)=>
              <tr key={label}><th scope="row">{label}</th>{selectedRuns.map(r=>{
                const m=r.metrics;
                let value="Unavailable";
                if(m){
                  if(i===0) value=m.accuracy.graded ? m.accuracy.correct+"/"+m.accuracy.graded+" ("+rate(m.accuracy.correct,m.accuracy.graded)+")":"No graded replies";
                  else if(i===1) value=r.results.length+"/"+r.taskCount+" · "+m.accuracy.failed+" failed · "+m.accuracy.unscorable+" unscorable";
                  else if(i<5) {const x=m.failedLinks?.[(["all","essential","backup"] as const)[i-2]]; if(x)value=x.correct+"/"+x.graded+" · "+x.attempted+"/"+x.eligible+" attempted";}
                  else {const x=m.pairs[(["layout","criticalFailure","backupRoute"] as const)[i-5]];value=x.passed+" / "+x.scored+" / "+x.eligible;}
                }
                return <td key={r.id}>{value}</td>;
              })}</tr>)}
              {inputFingerprint && <tr><th scope="row">Both failed-link versions right<small>Essential and backup in the same set</small></th>{selectedRuns.map(r => {
                const pair = r.metrics?.failurePair;
                return <td key={r.id}>{!pair ? "Unavailable" : pair.scored
                  ? `${pair.passed}/${pair.scored} sets · ${pair.singleCorrect}/${pair.scored * 2} single diagrams · ${pair.scored}/${pair.eligible} sets scorable`
                  : `No set with both replies graded (0/${pair.eligible})`}</td>;
              })}</tr>}
              {second && <tr><th scope="row">Graded by both models<small>Same frozen image and question</small></th>{selectedRuns.map(r =>
                <td key={r.id}>{shared.length ? `${correctOn(r, shared)}/${shared.length} correct on the ${shared.length} shared tasks` : "No shared graded tasks"}</td>)}</tr>}
            </tbody></table></div>
          {inputFingerprint && <p className="sm:col-span-2 text-sm">Baseline calculated from this benchmark: always answering Yes scores {yes}/{tasks.length} overall
            and {failedYes}/{failedTasks.length} on the failed-link diagrams. A model that always gives the same answer passes no failed-link pair.</p>}
        </section>
      )}

      {runs.length === 0 && <p id="scores" className="text-sm text-[#5A626C]">No saved model runs for this experiment.</p>}
    </section>
  );
}


