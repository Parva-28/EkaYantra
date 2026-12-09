"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/backend";
import { modelLabel, savedRunLabel } from "@/lib/modelLabels";
import { useBackend } from "@/lib/useBackend";
import { EvaluationOptions, EvaluationRun, VisualTask } from "@/types/ekayantra";
import { ModelResult, NetworkComparisonView } from "./NetworkComparisonView";
import { HostedRunNote } from "./HostedRunNote";
import { VisionModelPicker } from "./VisionModelPicker";
import { Select } from "@/components/ui/Select";

const isActive = (run: EvaluationRun) => run.status === "queued" || run.status === "running";
export function EvaluationPanel({ experimentId, taskId, comparisonTasks, tasks, inputFingerprint }: {
  experimentId: string;
  tasks?: VisualTask[];
  taskId?: string;
  onInspectTask?: (id: string) => void;
  comparisonTasks?: VisualTask[];
  inputFingerprint?: string;
}) {
  const path = `/experiments/${experimentId}/evaluations`;
  const options = useBackend<EvaluationOptions>("/evaluation/options");
  const history = useBackend<EvaluationRun[]>(path);
  const { data: runs, refresh } = history;
  const allTasks=tasks ?? comparisonTasks ?? [];
  const [model, setModel] = useState("");
  const [directOverride,setDirect] = useState<boolean>();
  const [limitOverride,setTokenLimit] = useState<number>();
  const [stopOverride,setStop] = useState<boolean>();
  const [selectedRunId, setSelectedRunId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);
  const submission = useRef<{ model: string; limit: number; direct: boolean; stop: boolean; key: string } | null>(null);
  const loading = options.loading || history.loading;
  const models = options.data?.models ?? [];
  const selectedModel = models.includes(model) ? model : models[0];
  const isLocal = Boolean(selectedModel &&
    (options.data?.localModels?.includes(selectedModel) || selectedModel === options.data?.localModel));
  const isNvidia = Boolean(selectedModel && selectedModel === options.data?.nvidiaModel);
  const isOpenRouter = Boolean(selectedModel && !isLocal && !isNvidia && options.data?.provider === "OpenRouter");
  const canSetReasoning = isOpenRouter && selectedModel === "nvidia/nemotron-3.5-super-vl:free";
  const gridDefaults = canSetReasoning && allTasks[0]?.questionType === "grid-path";
  const direct = directOverride ?? gridDefaults;
  const tokenLimit = limitOverride ?? (gridDefaults ? 4096 : 1024);
  const stopOnEmptyLimit = isOpenRouter && (stopOverride ?? gridDefaults);
  const requestDirect = direct && canSetReasoning;
  const activeRun = runs?.find(isActive);
  const selectedRun = runs?.find((run) => run.id === selectedRunId) ?? runs?.[0];
  const result = selectedRun?.results.find((item) => item.taskId === taskId);
  const graded = selectedRun ? selectedRun.summary.correct + selectedRun.summary.incorrect : 0;

  const failures=selectedRun?.results.filter(r=>r.status==="incorrect" || r.status==="error" || r.status==="unscorable") ?? [];
  const outputLimited = selectedRun?.results.filter(r=>r.finishReason==="max_output_tokens").length ?? 0;
  useEffect(() => {
    if (!activeRun) return;
    const timer = window.setTimeout(refresh, 2000);
    return () => window.clearTimeout(timer);
  }, [activeRun, refresh]);

  async function startEvaluation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (lock.current || submitting || activeRun || !selectedModel) return;
    lock.current = true;
    setSubmitting(true);
    setError("");
    try {
      if (submission.current?.model !== selectedModel || submission.current.limit !== tokenLimit || submission.current.direct !== requestDirect || submission.current.stop !== stopOnEmptyLimit) {
        const key = Array.from(crypto.getRandomValues(new Uint32Array(4)),
          (value) => value.toString(16).padStart(8, "0"),
        ).join("");
        submission.current = { model: selectedModel, limit: tokenLimit, direct: requestDirect, stop: stopOnEmptyLimit, key };
      }
      const run = await api<EvaluationRun>(path, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": submission.current.key,
        },
        body: JSON.stringify({ model: selectedModel, ...(isOpenRouter ? {maxOutputTokens: tokenLimit, stopOnEmptyLimit, ...(requestDirect ? {reasoningEffort:"none"} : {})} : {}) }),
      });
      submission.current = null;
      setSelectedRunId(run.id);
      history.retry();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not start evaluation.");
    } finally {
      lock.current = false;
      setSubmitting(false);
    }
  }

  return (
    <>
    {comparisonTasks && <NetworkComparisonView tasks={comparisonTasks} runs={runs ?? []} inputFingerprint={inputFingerprint} />}
    <section id="run-evaluation" className="space-y-5 rounded-xl border border-[#DCE4E9] bg-[#FFFEFB] p-5 sm:p-6">
      <h2 className="text-xl font-semibold text-[#182330]">Run evaluation</h2>
      {allTasks.some(t=>t.family==="network-diagrams")&&<Link className="review-link" href={`/experiments/${experimentId}/investigate`}>Investigate model behavior</Link>}
      {loading && <p role="status" className="text-sm text-[#5A626C]">Loading evaluation data…</p>}
      {options.error && <p role="alert" className="text-sm text-[#9E3B2B]">{options.error} <button type="button" className="underline" onClick={options.retry}>Retry setup check</button></p>}
      {history.error && <p role="alert" className="text-sm text-[#9E3B2B]">{history.error} <button type="button" className="underline" onClick={history.retry}>Reload runs</button></p>}
      {options.data && models.length === 0 && (
        <p className="text-sm text-[#5A626C]">
          Saved runs open without an API key. To send new requests, <Link className="underline" href="/models">connect your own model</Link>.
        </p>
      )}
      {options.data && models.length > 0 && (
        <form onSubmit={startEvaluation} className="space-y-4">
          <VisionModelPicker options={options.data} selected={selectedModel}
            disabled={submitting || Boolean(activeRun)}
            onSelect={id => {setModel(id);setDirect(undefined);setTokenLimit(undefined);setStop(undefined);}} />
          {isOpenRouter && <details className="rounded-lg border border-[#E4E8EB] bg-[#FAFBFC] px-4 py-3 text-sm"><summary className="cursor-pointer font-medium text-[#315B85]">Evaluation settings</summary><div className="mt-3 space-y-3">
          <label className="form-field">Output limit per request
            <Select aria-label="Output limit per request" value={tokenLimit} disabled={submitting || Boolean(activeRun)} onChange={e=>setTokenLimit(Number(e.target.value))}>
              {[1024,4096,8192].map(n=><option key={n} value={n}>{n.toLocaleString()} tokens</option>)}
            </Select>
          </label>
          {canSetReasoning && <label className="form-field">Answer mode
            <Select aria-label="Answer mode" disabled={submitting || Boolean(activeRun)} value={direct ? "direct" : "default"} onChange={e=>setDirect(e.target.value==="direct")}>
              <option value="default">Model default</option><option value="direct">Direct answer (reasoning off)</option>
            </Select>
          </label>}
          {isOpenRouter && allTasks.length > 1 && <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={stopOnEmptyLimit} disabled={submitting || Boolean(activeRun)} onChange={e=>setStop(e.target.checked)}/>
            Stop the batch if the output limit is reached without an answer
          </label>}
          </div></details>}
          {isOpenRouter && <p className="text-xs text-[#5A626C]">
            {allTasks.length || 1} planned OpenRouter {allTasks.length > 1 ? "requests" : "request"}{selectedModel?.endsWith(":free") ? " using a free model." : ". Model charges may apply."}
          </p>}
          {isNvidia && <p className="text-xs text-[#5A626C]">
            {allTasks.length || 1} planned NVIDIA Build {allTasks.length > 1 ? "requests" : "request"} using your account’s trial allowance. Zero automatic retries.
          </p>}
          {isLocal && <p className="text-xs text-[#5A626C]">Runs on this computer. No external calls.</p>}
          {options.data.hostedDemo && <HostedRunNote />}
          <button type="submit" disabled={!selectedModel || loading || submitting || Boolean(activeRun) || Boolean(history.error)}
            className="min-h-11 w-full rounded-lg bg-[#315B85] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#24496f] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#315B85] disabled:cursor-not-allowed disabled:opacity-50">
            {submitting ? "Starting…" : "Run evaluation"}
          </button>
          {error && <p role="alert" className="text-sm text-[#9E3B2B]">{error}</p>}
        </form>
      )}
      {activeRun && (
        <div role="status" className="text-sm text-[#2A537A]">
          {activeRun.status === "queued" ? "Evaluation queued" : `Evaluating with ${modelLabel(activeRun.model)}`} · {activeRun.results.length} of {activeRun.taskCount} processed
          {activeRun.id !== selectedRun?.id && <button className="choice ml-2" type="button" onClick={()=>setSelectedRunId(activeRun.id)}>View running result</button>}
        </div>
      )}
      {!history.loading && !history.error && runs?.length===0 && <p className="text-sm">No saved evaluations for this task set yet.</p>}
      {selectedRun && (
        <div className="space-y-3 border-t border-[#E4E1DB] pt-3">
          {taskId && <div aria-label="Evaluation result" className="rounded-lg border border-[#DCE7EE] bg-[#F4F8FB] p-4">
            <ModelResult result={result} prominent />
          </div>}
          {runs && runs.length > 1 && <div className="grid gap-1.5">
            <label htmlFor="evaluation-run" className="text-xs font-medium">Saved runs</label>
            <Select id="evaluation-run" value={selectedRun.id}
              onChange={(event) => setSelectedRunId(event.target.value)}>
              {runs.map((run, index) => (
                <option key={run.id} value={run.id}>{savedRunLabel(run.model, runs.length - index)}</option>
              ))}
            </Select>
          </div>}
          {!taskId && <p className="text-sm font-medium text-[#315B85]">
            {graded ? selectedRun.summary.correct + "/" + graded + " correct" : "No graded answers"} · {selectedRun.results.length}/{selectedRun.taskCount} attempted
          </p>}
          <Link className="review-link" href={`/experiments/${experimentId}/review/${selectedRun.id}/${taskId ?? allTasks[0]?.id ?? selectedRun.results[0]?.taskId}`}>Run details &amp; task review <span aria-hidden="true">↗</span></Link>
          {outputLimited > 0 && <p className="rounded-md bg-[#FAF1EB] p-3 text-sm">{outputLimited} of {selectedRun.results.length} attempted responses reached the output limit{selectedRun.requestSettings?.maxOutputTokens ? ` (${selectedRun.requestSettings.maxOutputTokens.toLocaleString()} tokens per request)` : ""} before completion.</p>}
          {selectedRun.stopReason === "empty-output-limit" && <p role="status">Batch stopped after an empty, token-limited response. {selectedRun.taskCount-selectedRun.results.length} requests were left unsent.</p>}
          {selectedRun.status === "interrupted" && <p className="text-xs">Saved results are available. Start a new run to evaluate the whole experiment again.</p>}
          {failures.length > 0 && <Link className="review-link" href={`/experiments/${experimentId}/review/${selectedRun.id}/${failures[0].taskId}`}>Failure analysis · {failures.length} {failures.length === 1 ? "response" : "responses"} <span aria-hidden="true">↗</span></Link>}

        </div>
      )}
    </section>
    </>
  );
}

