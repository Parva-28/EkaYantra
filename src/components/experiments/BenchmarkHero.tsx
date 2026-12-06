"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import type { ExperimentRecord, VisualTask } from "@/types/ekayantra";

const variants = [
  ["essential-failure", "Essential link down"],
  ["backup-failure", "Backup available"],
  ["original", "Original"],
  ["rearranged", "Rearranged"],
] as const;

type Variant = (typeof variants)[number][0];

export function BenchmarkHero({ experiment, tasks, loading, tour }: {
  experiment?: ExperimentRecord;
  tasks: VisualTask[];
  loading: boolean;
  tour?: ReactNode;
}) {
  const [variant, setVariant] = useState<Variant>(variants[0][0]);
  const [showProof, setShowProof] = useState(false);
  const task = tasks.find(item => item.comparison?.setIndex === 0 && item.comparison.variant === variant);
  const image = showProof ? task?.explanationImage : task?.questionImage;
  const label = variants.find(([id]) => id === variant)?.[1];
  const href = experiment && `/experiments/${experiment.id}`;

  return (
    <header className="research-hero">
      <div className="research-copy">
        <p data-tour="benchmark" className="research-label">Controlled Network Benchmark</p>
        <h1>Can AI read <em>the route?</em></h1>
        <p className="research-lede">One link fails. Can a vision model tell whether the service is actually cut off?</p>
        <div className="research-actions">
          {href ? <Link className="research-primary" href={href}>Open benchmark <span aria-hidden="true">↗</span></Link> :
            <Link className="research-primary" href="/method">Read the method <span aria-hidden="true">↗</span></Link>}
          {href && experiment?.evaluationStatus === "evaluated" && <Link className="research-secondary" href={href + "#scores"}>See model results <span aria-hidden="true">→</span></Link>}
          {tour}
        </div>
      </div>
      <section className="evidence-console" aria-label="Interactive benchmark diagram">
        <div className="console-heading">
          <h2 data-tour="proof">Inspect one network</h2>
          {task && <span>{showProof ? "Reviewer proof" : "Clean model input"}</span>}
        </div>
        {task && image ? <>
          <div className="console-variants" role="group" aria-label="Diagram variant">
            {variants.map(([id, name]) => <button key={id} type="button" aria-pressed={variant === id}
              onClick={() => { setVariant(id); setShowProof(false); }}>{name}</button>)}
          </div>
          <div className="console-image" id="hero-network">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img key={image} src={image} alt={showProof ? `${label}. ${task.explanation}` : `${label} network diagram. ${task.question}`} />
          </div>
          <div className="console-footer">
            <div aria-live="polite">
              <strong>{showProof ? `Verified answer · ${task.referenceAnswer}` : "Can Computer A reach Server B?"}</strong>
              <p>{showProof ? task.explanation : "Use only active connections."}</p>
            </div>
            {task.explanationImage && <button type="button" className="console-proof" aria-expanded={showProof}
              aria-controls="hero-network" onClick={() => setShowProof(value => !value)}>
              {showProof ? "Show clean input" : "Reveal proof"}
            </button>}
          </div>
        </> : <p className="console-empty" role="status">
          {loading ? "Loading the saved benchmark diagram…" : "The saved diagram is unavailable. You can still read the verification method."}
        </p>}
      </section>
    </header>
  );
}
