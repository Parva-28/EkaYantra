"use client";
import { useState } from "react";
import { TaskImage, VerificationEvidence } from "@/components/tasks/TaskImage";
import { VisualTask } from "@/types/ekayantra";

export function TaskPreview({ task, children }: { task?: VisualTask; children?: React.ReactNode }) {
  const [proof, setProof] = useState(false);
  return <section className="panel task-preview space-y-4 self-start" aria-label="Task preview">
    <header><h2 className="text-lg font-semibold">Task preview</h2></header>
    {children}
    {task && <>
      <div className="preview-switch" role="group" aria-label="Preview image">
        <button type="button" className="choice" aria-pressed={!proof} onClick={() => setProof(false)}>Clean input</button>
        <button type="button" className="choice" aria-pressed={proof} onClick={() => setProof(true)}>Verification proof</button>
      </div>
      <TaskImage task={task} explanation={proof} />
      <p>{task.question}</p>
      {proof && <><p><strong>Reference answer</strong> · {task.referenceAnswer}</p><p>{task.explanation}</p><VerificationEvidence task={task}/></>}
    </>}
  </section>;
}

