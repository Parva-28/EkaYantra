"use client";
import Link from "next/link";
import { modelLabel } from "@/lib/modelLabels";
import {useBackend} from "@/lib/useBackend";
import {StudyScorecard} from "@/components/experiments/StudyScorecard";
import {UnderstandingStudy} from "@/components/experiments/UnderstandingStudy";
import {TrustAudit} from "@/components/experiments/TrustAudit";
import type {FailurePair} from "@/types/ekayantra";
type Coverage = { correct: number; graded: number; eligible: number };
type MatchedCounts = { eligible: number; paired: number; qwenCorrect: number; nemotronCorrect: number };
type HostedPair = MatchedCounts & {
  qwenRunId: string;
  nemotronRunId: string;
  failedLinks?: Record<"all" | "essential" | "backup", MatchedCounts>;
  excluded?: { taskId: string; setIndex: number; variant: string; reason: string; qwenStatus: string; nemotronStatus: string }[];
};
type Run = {
  model: string;
  provider: string;
  status: string;
  study?: string;
  runId: string;
  settings?: {responseInstruction?: string; reasoningEffort?:string; maxOutputTokens?: number};
  requestError?: string;
  summary: {correct:number;incorrect:number;unscorable:number;error:number};
  attempted: number;
  eligible: number;
  metrics: {failedLinks: {all: Coverage; essential: Coverage; backup: Coverage}; failurePair?: FailurePair};
};
type Audit = {
  frontierStatus: string;
  primary: string;
  pilot: string;
  holdout: string;
  hosted: string;
  hostedPair?: HostedPair;
  routeEvidence?: {runId:string;model:string;attempted:number;eligible:number;correct:number;valid:number;correctYes:number;example?:{taskId:string;explanation:string}}[];
  experiments: {id:string;name:string;tasks:number;verified:boolean;errors:string[];runs:Run[]}[];
  weights: Record<string,number>;
};
function scoreText(score: Coverage) {
  return score.graded ? `${score.correct}/${score.graded} correct / ${score.graded}/${score.eligible} graded` : `0/${score.eligible} graded`;
}
function blockedBeforeReply(run: Run) {
  return run.attempted > 0 && run.summary.error === run.attempted;
}

const variantLabels: Record<string, string> = {
  original: "Original", rearranged: "Rearranged", "essential-failure": "Essential link failure",
  "backup-failure": "Backup route survives",
};
const replyLabels: Record<string, string> = {
  correct: "Correct", incorrect: "Incorrect", unscorable: "Unscorable", error: "Request failed", missing: "Missing response",
};

function HostedComparison({ pair, experimentId }: { pair: HostedPair; experimentId: string }) {
  const rows: [string, MatchedCounts][] = [["All diagrams", pair]];
  if (pair.failedLinks) {
    rows.push(["All failed links", pair.failedLinks.all], ["Actual disconnections", pair.failedLinks.essential],
      ["Surviving backups", pair.failedLinks.backup]);
  }

  return <section className="space-y-3 py-3" aria-labelledby="hosted-match">
    <div className="page-heading">
      <h3 id="hosted-match" className="text-lg font-semibold">Hosted comparison on identical inputs</h3>
      <a className="secondary-action" href={`/api/experiments/${experimentId}/judge-package`} download>
        Download hosted evidence
      </a>
    </div>
    <p>Only jointly graded replies with matching clean image hashes and prompt text count in this table. The run details record each provider’s request settings.</p>
    <div className="table-scroll"><table className="score-table">
      <thead><tr><th scope="col">Subset</th><th scope="col">Jointly graded / eligible</th>
        <th scope="col">Groq Qwen correct</th><th scope="col">Nemotron correct</th></tr></thead>
      <tbody>{rows.map(([label, row]) => <tr key={label}><th scope="row">{label}</th>
        <td>{row.paired}/{row.eligible}</td><td>{row.paired ? `${row.qwenCorrect}/${row.paired}` : "Unavailable"}</td>
        <td>{row.paired ? `${row.nemotronCorrect}/${row.paired}` : "Unavailable"}</td></tr>)}</tbody>
    </table></div>
    {pair.excluded && pair.excluded.length > 0 && <details className="rounded-lg border border-border p-3">
      <summary>Why {pair.excluded.length} diagrams were excluded</summary>
      <ul className="mt-2 space-y-2">{pair.excluded.map(row => <li key={row.taskId}>
        <strong>Set {row.setIndex + 1} · {variantLabels[row.variant] ?? row.variant}</strong>
        <p className="text-sm text-muted">{row.reason}.</p>
        <Link className="enlarge" href={`/experiments/${experimentId}/review/${pair.qwenRunId}/${row.taskId}`}>
          Qwen · {replyLabels[row.qwenStatus] ?? row.qwenStatus}
        </Link>
        <Link className="enlarge" href={`/experiments/${experimentId}/review/${pair.nemotronRunId}/${row.taskId}`}>
          Nemotron · {replyLabels[row.nemotronStatus] ?? row.nemotronStatus}
        </Link>
      </li>)}</ul>
    </details>}
  </section>;
}

function DiagnosticScores({ evidence }: { evidence: Audit }) {
  const studies = evidence.experiments.filter(exp => exp.id !== evidence.pilot);
  return <section className="panel space-y-4" aria-labelledby="diagnostic-scores">
    <h2 id="diagnostic-scores" className="text-xl font-semibold">How often did models miss a real disconnection?</h2>
    <p>Always answering Yes scores 12/16 overall and 0/4 on actual disconnections. These columns show where each model earned its score. The last column counts a set only when both its failed-link diagrams are right, so one repeated answer scores zero.</p>
    {evidence.hostedPair && <HostedComparison pair={evidence.hostedPair} experimentId={evidence.hosted} />}
    {studies.map(study => {
      const selected = study.id === evidence.hosted
        ? study.runs.filter(run => ["frontier-comparison-dec2026","groq-qwen-dec2026","nvidia-mistral-dec2026"].includes(run.study ?? "") || run.summary.correct + run.summary.incorrect > 0)
        : study.runs.filter((run, index, all) => run.summary.correct + run.summary.incorrect > 0 && all.findIndex(other => other.model === run.model && other.summary.correct + other.summary.incorrect > 0) === index);
      const scoredRuns = selected.filter(run => !blockedBeforeReply(run));
      const blockedRuns = selected.filter(blockedBeforeReply);
      const title = study.id===evidence.holdout ? "Unseen holdout / 16 diagrams" : study.id===evidence.hosted ? "Hosted comparison / 16 frozen diagrams" : "Primary benchmark / 16 diagrams";
      return <div key={study.id} className="space-y-2">
        <h3 className="font-semibold"><Link href={`/experiments/${study.id}`} className="enlarge">{title}</Link></h3>
        {scoredRuns.length === 0 ? <p>No scored comparison is saved for this study yet.</p> :
          <div className="table-scroll"><table className="score-table"><thead><tr>
            <th scope="col">Model</th><th scope="col">Overall</th><th scope="col">Actual disconnections</th><th scope="col">Surviving backups</th><th scope="col">Both of a pair right</th>
          </tr></thead><tbody>{scoredRuns.map(run => {
            const overall = {correct:run.summary.correct,graded:run.summary.correct+run.summary.incorrect,eligible:run.eligible};
            return <tr key={run.runId}><th scope="row">{modelLabel(run.model)}<small>{run.model}</small><small>{run.provider} · {run.attempted}/{run.eligible} attempted</small>{study.id===evidence.hosted && <small>{run.study ? "Current protocol" : "Earlier protocol"} / {run.settings?.maxOutputTokens ?? "Unknown"}-token ceiling{run.settings?.reasoningEffort==="none"?" / reasoning disabled on request":""}</small>}{run.requestError && <small>{run.requestError}</small>}</th>
              <td>{scoreText(overall)}</td><td>{scoreText(run.metrics.failedLinks.essential)}</td><td>{scoreText(run.metrics.failedLinks.backup)}</td>
              <td>{run.metrics.failurePair?.scored ? `${run.metrics.failurePair.passed}/${run.metrics.failurePair.scored} sets` : "No scorable set"}</td></tr>;
          })}</tbody></table></div>}
        {blockedRuns.length > 0 && <section className="space-y-2 border-t border-border pt-3">
          <h4 className="font-semibold">Provider requests that returned no reply</h4>
          <ul className="grid gap-2 sm:grid-cols-2">
            {blockedRuns.map(run => (
              <li key={run.runId} className="rounded-lg border border-border bg-surface p-3">
                <p className="font-semibold">{run.provider} · {modelLabel(run.model)}</p>
                <p className="text-sm text-muted">{run.requestError ?? "The provider rejected the request."}</p>
                <p className="mt-1 text-sm">No score available · {run.attempted}/{run.eligible} attempted</p>
              </li>
            ))}
          </ul>
        </section>}
        {study.id===evidence.holdout && <p>Four new topologies were frozen before inference. Both local models used the same answer settings as on the primary set. SmolVLM again missed all four disconnections despite scoring 12/16 overall.</p>}
        {study.id===evidence.hosted && <p>The current runs used identical frozen images and prompt text. The token ceilings and provider settings are listed with each result.</p>}
      </div>;
    })}
    {evidence.routeEvidence?.map(run => <div key={run.runId} className="review-observation">
      <h3 className="font-semibold">Could Qwen show a working route?</h3>
      <p>{run.attempted}/{run.eligible} failed-link diagrams attempted. {run.valid}/{run.correctYes} correct Yes verdicts included a valid route.</p>
      {run.example && <><p>{run.example.explanation}</p><Link className="enlarge"
        href={`/experiments/${evidence.primary}/investigate?view=route&run=${run.runId}&task=${run.example.taskId}`}>Inspect the model’s route and verified proof</Link></>}
    </div>)}
  </section>;
}
const requirements=[
 ["A chosen image family and practical visual problem","Network diagrams support checking whether an outage breaks a route to a service."],
 ["An automated pipeline for synthetic images, questions and verifiable answers","The generator constructs graphs, builds reachability questions, renders clean PNGs, and saves independently checked answers."],
 ["Enough visual evidence to answer each question","Visible device labels, active and failed links, and an embedded legend define each simplified network. Reading the connections is necessary to answer."],
 ["Reference answers validated independently of the model","NetworkX solves the active graph. A separately implemented BFS traverses its links. A disagreement rejects the generated batch."],
 ["Meaningful variation","Each set controls four conditions — original, rearranged, essential failure, and failure with a surviving backup. Seeds vary topology and failure position."],
 ["Evaluation and investigation of model strengths and weaknesses","Saved replies are graded with coverage counts, paired scores and an eight-failure breakdown. Open an individual reply to inspect its input and proof."],
 ["Frontier multimodal models","Mistral Large 4 (an open-weight model of about 1T parameters) scored 16/16 on the frozen benchmark and 16/16 on its unseen holdout. Qwen 3.8 (27B), Nemotron 3.5 Super VL (120B), Nemotron 3 Nano Omni (30B), GPT-4o mini, Gemini 2.5 Flash-Lite and two local models are also saved. The organizers publish no list of accepted models, so each model’s size and provider are listed for them to judge."],
];
export function MethodView(){
 const {data,loading,error,retry}=useBackend<Audit>("/submission/evidence");
 return <div className="space-y-7">
 <header className="page-heading"><div><p className="section-label">Visual Task Factory · submission evidence</p><h1>Can AI distinguish an outage from a surviving route?</h1></div><Link className="primary-action" href="/experiments/51e7ef3b6f794556bcbd29f3dd992375">Inspect the benchmark</Link></header>
 {data&&<DiagnosticScores evidence={data}/>}
 <StudyScorecard slug="cross-family" heading="Where do models succeed or struggle across visual skills?"
   intro="The same factory generated 36 question types across 20 of its 25 image families at medium difficulty, 4 frozen tasks each, and ran them on five models from 0.5B to about 1T parameters. The five technical document families were added after the study and have no saved model scores."/>
 <UnderstandingStudy/>
 <StudyScorecard slug="difficulty-sweep" heading="At what difficulty do models start to fail?"
   intro="Six question types at easy, medium and hard. Harder means more structure (larger networks, grids, tables, more objects) or a smaller visual margin (gauge and lab readings close to the threshold)."/>
 <section className="panel space-y-4"><h2 className="text-xl font-semibold">The problem we chose</h2><p>During an infrastructure incident, an engineer reads a network diagram to decide whether a service remains reachable after a link fails. A mistaken Yes can hide a disconnection. A mistaken No can trigger unnecessary repair or escalation. EkaYantra tests whether a vision model reads the actual connections, recognizes the failed link, and follows an available backup route.</p><p>Our primary submission uses synthetic network diagrams and active-link reachability. Every device forwards traffic, active links work in both directions, and failed links cannot carry traffic. These assumptions appear with the task. The benchmark measures diagram reasoning under these rules.</p></section>
 <section className="panel space-y-4"><h2 className="text-xl font-semibold">How the answer becomes trustworthy</h2>
 <div className="source-studio">{[
 ["Generate","A reproducible graph, readable diagram and question share the same saved task."],
 ["Verify","NetworkX and independent BFS must agree. Layout and rendered-image checks run before saving."],
 ["Evaluate","The model receives the clean image and question. The saved proof and reference stay with the evaluator."],
 ["Inspect","Compare the raw reply with the answer key, trace the proof, and reproduce the scores offline."]
 ].map(([title,text])=><div className="source-card" key={title}><strong>{title}</strong><p>{text}</p></div>)}</div>
 </section>
 <section className="panel space-y-4"><h2 className="text-xl font-semibold">What the four diagrams isolate</h2><p>The original and rearranged networks have the same nodes, labels and links. Their answers both remain Yes. An essential-link failure changes one link and the answer becomes No. A different failed link leaves a backup route and the answer stays Yes. Both failure variants retain the original positions.</p><p>A model that always says Yes gets 12/16 overall. On the eight failed-link images it gets 4/8. Paired scores count a comparison as passed only when both its original and variant answers are correct.</p><Link className="enlarge" href="/experiments/51e7ef3b6f794556bcbd29f3dd992375/investigate?view=challenge">Try the judge’s challenge ↗</Link></section>
 <TrustAudit/>
 {loading&&<p role="status">Loading the saved audit evidence…</p>}{error&&<p role="alert">{error} <button className="choice" onClick={retry}>Reload</button></p>}
 {data&&<><section className="panel space-y-4"><h2 className="text-xl font-semibold">What the saved evaluations show</h2>
 {data.experiments.map(exp=><article key={exp.id} className="space-y-3 border-t border-[#DCE4E9] pt-4"><Link className="enlarge" href={`/experiments/${exp.id}`}>{exp.name} · {exp.tasks} diagrams ↗</Link><p>{exp.verified?"Audit verified the saved clean-image hashes, graph answers, layouts, reconstructed clean renders and saved grades.":"Audit needs attention."}</p><div className="table-scroll"><table className="score-table"><thead><tr>{["Model","Provider","Correct / graded","Attempted / tasks","Unscorable","Failed"].map(t=><th key={t}>{t}</th>)}</tr></thead><tbody>{exp.runs.map((run,i)=>{const graded=run.summary.correct+run.summary.incorrect;return <tr key={i}><td>{modelLabel(run.model)}</td><td>{run.provider}</td><td>{graded?`${run.summary.correct}/${graded} · ${(100*run.summary.correct/graded).toFixed(1)}%`:"No score available"}</td><td>{run.attempted}/{run.eligible}</td><td>{run.summary.unscorable}</td><td>{run.summary.error}</td></tr>})}</tbody></table></div>{exp.id===data.pilot&&<p className="text-sm">Both models in the earlier hosted pilot were evaluated on the same 10 task IDs. Per-response image hashes and exact prompt settings were not recorded in those legacy replies, which limits retrospective provenance.</p>}</article>)}
 <p>{data.frontierStatus}</p><p>The completed 10-task hosted pilot scored 7/10 for GPT-4o mini and 6/10 for Gemini 2.5 Flash-Lite. The controlled local comparison scored 13/16 for Qwen3-VL and 12/16 for SmolVLM in their completed graded runs. These small samples describe performance on the saved diagrams. They do not establish deployment reliability.</p>
 <div className="review-observation"><h3 className="font-semibold">The overall score can hide missed outages</h3><p>In the completed SmolVLM run, the model scored 12/16 overall but answered none of the four essential-link failures correctly. It answered all four surviving-backup cases correctly. Its 4/8 failed-link score matches the always-Yes baseline.</p><p>Qwen scored 13/16 overall and 5/8 on failed-link diagrams. It identified 2/4 real disconnections and 3/4 surviving backups. Both models passed all four original/rearranged layout pairs. On these diagrams, preserved layout performance was stronger than distinguishing the two failure cases.</p></div>

 </section>
 <section className="panel space-y-4"><h2 className="text-xl font-semibold">Requirement-by-requirement evidence</h2>{requirements.map(([title,body])=><div key={title}><h3 className="font-semibold">{title}</h3><p>{body}</p></div>)}</section>
 <section className="panel space-y-4"><h2 className="text-xl font-semibold">How this addresses the judging criteria</h2><div className="review-images">{Object.entries(data.weights).map(([label,weight])=><div key={label}><h3 className="font-semibold">{label} · {weight}%</h3><p>{{
 "Working Implementation":"Generate, inspect, evaluate, reload and export through the website. The downloaded evidence package also works offline.",
 "Accuracy & Validation":"Independent graph solvers, render checks, per-image hashes and offline score recomputation make the reference and grading inspectable.",
 "Meaningful Variation":"Topology, layout and failed-link interventions test distinct visual challenges on controlled related diagrams.",
 "Originality & Engineering":"The judge challenge, image-hidden comparison, per-hop route checker and resumable saved investigations extend the core benchmark.",
 "Practical Impact & Clarity":"A concrete incident-triage scenario connects each wrong answer with a missed outage or unnecessary escalation."
 }[label]}</p></div>)}</div></section></>}
 <section className="panel space-y-4"><h2 className="text-xl font-semibold">Inspect and reproduce the evidence</h2><p>The offline evidence package holds the main benchmark’s images, proofs, saved replies and the challenge. The project’s verifier can check its image hashes and recompute its grades. Additional image families, uploads and generated scenes are available as extensions. The submission’s controlled study centers on network diagrams.</p><a className="primary-action" href="/api/experiments/51e7ef3b6f794556bcbd29f3dd992375/judge-package">Download offline evidence</a><p className="text-sm">Extract and open review.html. No install or API key needed.</p></section>
 </div>
}
