"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useBackend } from "@/lib/useBackend";
import { ExperimentDetail } from "@/lib/backend";
import { EvaluationRun } from "@/types/ekayantra";
import { responseAnalysis } from "@/lib/responseAnalysis";
import { modelLabel } from "@/lib/modelLabels";
import { TaskImage, VerificationEvidence } from "@/components/tasks/TaskImage";

export function TaskReview() {
  const { id, runId, taskId } = useParams<{id:string;runId:string;taskId:string}>();
  const detail = useBackend<ExperimentDetail>(`/experiments/${id}`);
  const history = useBackend<EvaluationRun[]>(`/experiments/${id}/evaluations`);
  if (detail.loading || history.loading) return <p role="status">Loading saved evidence…</p>;
  if (detail.error || history.error) return <div role="alert"><p>{detail.error || history.error}</p><button className="choice" onClick={()=>{detail.retry();history.retry();}}>Reload evidence</button></div>;
  const run = history.data?.find(r=>r.id===runId);
  const task = detail.data?.tasks.find(t=>t.id===taskId);
  if (!run || !task) return <p>This saved task or run could not be found. <Link href={`/experiments/${id}`}>Open experiment</Link></p>;
  const result = run.results.find(r=>r.taskId===taskId);
  const analysis = responseAnalysis(task, result);
  const graded = run.summary.correct + run.summary.incorrect;
  const mismatch = result?.imageSha256 && result.imageSha256!==task.imageSha256;
  const input = {...task, questionImage: task.questionImage && `${task.questionImage}?expected_hash=${result?.imageSha256 ?? task.imageSha256}`};
  return <div className="review-page space-y-6">
    <Link className="enlarge" href={`/experiments/${id}`}>← Back to experiment</Link>
    <header><p className="section-label">{modelLabel(run.model)} · {run.provider}</p><h1>{task.title}</h1><p className="mt-2">{task.question}</p></header>
    <nav className="review-task-nav" aria-label="Review tasks">{detail.data!.tasks.map(t=>{
      const response=run.results.find(r=>r.taskId===t.id);
      return <Link key={t.id} aria-current={t.id===taskId?"page":undefined} href={`/experiments/${id}/review/${runId}/${t.id}`}>{t.title}<small>{response?.status ?? "Missing"}</small></Link>;
    })}</nav>
    <div className="review-verdict">
      <div><p>Model answer</p><strong>{result?.prediction || "No answer received"}</strong></div>
      <div><p>Verified answer</p><strong>{result?.expectedAnswer ?? task.referenceAnswer}</strong></div>
      <div data-grade={result?.status}><span className="model-grade">{result?.status==="error"?"Request failed":result?.status ?? "Missing"}</span><p className="mt-2">{result?.latencyMs != null ? `${(result.latencyMs/1000).toFixed(2)} seconds` : "Awaiting response"}</p></div>
    </div>
    <div className="review-images">
      <section className="panel space-y-3"><h2>Image sent to the model</h2>{mismatch?<p role="alert">The saved result hash differs from the current image. Input integrity needs review.</p>:<TaskImage task={input}/>}<p className="text-sm">{task.assumptions}</p></section>
      <section className="panel space-y-3"><h2>Why the reference answer is correct</h2><TaskImage task={task} explanation/><p>{task.explanation}</p><VerificationEvidence task={task}/></section>
    </div>
    <div className="review-images">
      <section className="panel space-y-4"><h2>{result?.status==="incorrect"?"Why this answer is incorrect":"Response analysis"}</h2><p>{analysis.reason}</p>
      {analysis.observation && <div className="review-observation"><h3>What the image shows</h3><p>{analysis.observation}</p></div>}
      {analysis.possible && <div className="review-observation"><h3>Possible explanation</h3><p>{analysis.possible}</p><p className="mt-2 text-sm">The reply alone cannot establish how the model interpreted the image.</p></div>}
      <h3>Raw model reply</h3><pre className="review-raw">{result?.rawResponse || result?.error || "No response text recorded."}</pre>
      {result?.matchedMisconceptions?.map(m=><p key={m}>Possible explanation · {m}</p>)}</section>
      <section className="panel space-y-4"><h2>Run coverage</h2>
        <div className="coverage-bar" role="img" aria-label={`${run.summary.correct} correct, ${run.summary.incorrect} incorrect, ${run.summary.unscorable} unscorable, ${run.summary.error} failed out of ${run.taskCount}`}>
          {(["correct","incorrect","unscorable","error"] as const).map(status=><span key={status} data-status={status} style={{width:`${100*run.summary[status]/run.taskCount}%`}}/>)}
        </div>
        <p>{run.summary.correct} correct · {run.summary.incorrect} incorrect · {run.summary.unscorable} unscorable · {run.summary.error} failed</p><p>{run.results.length}/{run.taskCount} attempted · {graded}/{run.taskCount} graded · {run.taskCount-run.results.length} missing</p>
        <dl className="run-detail-list"><dt>Model ID</dt><dd>{run.model}</dd><dt>Returned model</dt><dd>{result?.providerModel ?? "Unavailable"}</dd><dt>Provider</dt><dd>{run.provider}</dd><dt>Run status</dt><dd>{run.status}</dd><dt>Reported usage</dt><dd>{result?.usage?.total_tokens ?? "Unavailable"} tokens</dd><dt>Reported cost</dt><dd>{result?.usage?.cost != null ? `$${result.usage.cost}` : "Unavailable"}</dd></dl>
        {run.requestSettings && <details><summary>Request settings</summary><pre className="review-raw">{JSON.stringify(run.requestSettings,null,2)}</pre></details>}
      </section>
    </div>
  </div>;
}
