"use client";

import { FormEvent, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { SceneProof } from "./SceneProof";
import { api, ExperimentDetail } from "@/lib/backend";
import { ExperimentRecord, SceneOval, VisualTask } from "@/types/ekayantra";
import { DescribeSceneForm } from "./DescribeSceneForm";
import { EvaluationPanel } from "./EvaluationPanel";

export function DescribedSceneDetails({ experiment, task, onReviewed }: {
  experiment: ExperimentRecord;
  task: VisualTask;
  onReviewed: () => void;
}) {
  const router = useRouter();
  const [proof,setProof]=useState(false);
  const [oval,setOval]=useState<SceneOval | undefined>(task.annotation);
  const [subject,setSubject]=useState(task.subject || "");
  const [question, setQuestion] = useState(task.question);
  const [answer, setAnswer] = useState(task.referenceAnswer);
  const revisionKey=useRef("");
  const [confirmed, setConfirmed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [confirmedTask, setConfirmedTask] = useState<VisualTask | null>(null);
  const [regenerate, setRegenerate] = useState(false);
  const inFlight = useRef(false);
  const scene = confirmedTask ?? task;
  const reviewed = scene.verificationStatus === "human-verified";
  const field = "w-full rounded-md border border-[#D9D5CD] bg-white px-3 py-2 text-sm";

  async function confirmReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current || !confirmed || !oval) return;
    inFlight.current = true;
    setSaving(true);
    setError("");
    try {
      const detail = await api<ExperimentDetail>(`/experiments/${experiment.id}/scene-review`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim(), referenceAnswer: answer.trim(), annotation: oval, subject, confirmed }),
      });
      setConfirmedTask(detail.tasks[0]);
      setProof(true);
      onReviewed();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not save the review.");
    } finally {
      setSaving(false);
      inFlight.current = false;
    }
  }

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="min-w-0 space-y-4">
        <SceneProof task={scene} oval={oval} proof={proof} setProof={setProof} onMark={o=>{setOval(o);setConfirmed(false);}}/>
        <button type="button" onClick={() => setRegenerate((open) => !open)} aria-expanded={regenerate}
          className="rounded-md border border-[#D9D5CD] bg-[#FFFEFB] px-3 py-2 text-sm text-[#252A30]">
          {regenerate ? "Cancel new image" : "Generate another image"}
        </button>
        {regenerate && <DescribeSceneForm initialPrompt={experiment.scenePrompt} />}
      </div>
      <div className="min-w-0 space-y-4">
        {reviewed ? (
          <>
            <section className="space-y-2 rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-5">
              <h2 className="text-sm font-semibold text-[#252A30]">Human-verified question</h2>
              <p className="break-words text-sm">{scene.question}</p>
              <p className="break-words text-sm text-[#2A537A]"><strong>Reference answer</strong> · {scene.referenceAnswer}</p>
            </section>
            <button className="choice" disabled={saving} onClick={async()=>{
              if(inFlight.current)return;inFlight.current=true;setSaving(true);setError("");
              try {
                revisionKey.current ||= crypto.randomUUID();
                const draft=await api<ExperimentRecord>(`/experiments/${experiment.id}/scene-revision`,{method:"POST",headers:{"Idempotency-Key":revisionKey.current}});
                router.push("/experiments/"+draft.id);
              } catch(e) {setError(e instanceof Error?e.message:"Could not open a new review.");}
              finally {inFlight.current=false;setSaving(false);}
            }}>Edit review on a copy</button>
            {error && <p role="alert">{error}</p>}
            <EvaluationPanel experimentId={experiment.id} taskId={scene.id} tasks={[scene]} />
          </>
        ) : (
          <form onSubmit={confirmReview} className="space-y-4 rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-5">
            <div className="space-y-1">
              <h2 className="text-sm font-semibold text-[#252A30]">Review the generated image</h2>
              <p className="text-xs text-[#5A626C]">Inspect the scene, then write a question and short answer based on what you can see.</p>
            </div>
            <fieldset disabled={saving} className="space-y-4">
              <label className="block space-y-1 text-sm font-medium">
                Question
                <textarea required maxLength={500} value={question} onChange={(event) => {setQuestion(event.target.value);setConfirmed(false);}}
                  rows={2} className={field} />
              </label>
              <label className="block space-y-1 text-sm font-medium">
                Reference answer
                <input required maxLength={200} value={answer} onChange={(event) => {setAnswer(event.target.value);setConfirmed(false);}} className={field} />
              </label>
              <label className="form-field">Object name (optional)
                <input maxLength={80} value={subject} onChange={e=>{setSubject(e.target.value);setConfirmed(false);}} placeholder="e.g. cat"/>
              </label>
              <button type="button" className="choice" onClick={()=>setProof(true)}>{oval ? "Adjust marked object" : "Mark the object"}</button>
              <label className="flex items-start gap-2 text-sm">
                <input type="checkbox" disabled={!oval} checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} className="mt-0.5" />
                I checked that the answer is supported by the image.
              </label>
            </fieldset>
            {error && <p role="alert" className="text-sm text-[#9E3B2B]">{error}</p>}
            <button type="submit" disabled={saving || !confirmed || !oval || !question.trim() || !answer.trim()}
              className="rounded-md bg-[#4779A8] px-4 py-2 text-sm font-medium text-white disabled:opacity-60">
              {saving ? "Saving…" : "Confirm answer"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}

