"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { IMAGE_FAMILIES } from "@/data/fixtures";
import type { ExperimentRecord, ImageFamilyId, VisualTask } from "@/types/ekayantra";

const variants = [
  ["essential-failure", "Essential link down"],
  ["backup-failure", "Backup available"],
  ["original", "Original"],
  ["rearranged", "Rearranged"],
] as const;

type Variant = (typeof variants)[number][0];

const looks = [
  ["original", "Original"],
  ["rotated", "Rotated 180°"],
  ["mirrored", "Mirrored"],
] as const;

type Look = (typeof looks)[number][0];

const NETWORK: ImageFamilyId = "network-diagrams";
const familyLabel = (id: ImageFamilyId) => IMAGE_FAMILIES.find(item => item.id === id)?.label ?? id;
const words = (value: string) => value.replace(/-/g, " ").replace(/^./, c => c.toUpperCase());
const pick = <T,>(items: T[]): T => items[Math.floor(Math.random() * items.length)];

export function BenchmarkHero({ experiment, tasks, library = [], loading, tour }: {
  experiment?: ExperimentRecord;
  tasks: VisualTask[];
  library?: VisualTask[];
  loading: boolean;
  tour?: ReactNode;
}) {
  const [variant, setVariant] = useState<Variant>(variants[0][0]);
  const [showProof, setShowProof] = useState(false);
  const [family, setFamily] = useState<ImageFamilyId>(NETWORK);
  const [otherId, setOtherId] = useState<string>();
  const [look, setLook] = useState<Look>("original");
  const showcase = library.filter(item => item.family !== NETWORK && item.questionImage && item.verificationStatus === "verified");
  const families = [...new Set(showcase.map(item => item.family))];
  const other = family === NETWORK ? undefined : showcase.find(item => item.id === otherId) ?? showcase.find(item => item.family === family);
  const task = other ?? tasks.find(item => item.comparison?.setIndex === 0 && item.comparison.variant === variant);
  const image = showProof ? task?.explanationImage : task?.questionImage;
  const label = other ? familyLabel(other.family) : variants.find(([id]) => id === variant)?.[1];
  const changeFamily = () => {
    const choices = [NETWORK, ...families].filter(id => id !== family);
    const next = pick(choices);
    setFamily(next); setShowProof(false); setLook("original");
    setOtherId(next === NETWORK ? undefined : pick(showcase.filter(item => item.family === next)).id);
  };
  const siblings = showcase.filter(item => item.family === family && item.id !== other?.id);
  const shuffleTask = () => {
    if (siblings.length) { setOtherId(pick(siblings).id); setShowProof(false); setLook("original"); }
  };
  const altered = Boolean(other) && look !== "original" && !showProof;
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
          <h2 data-tour="proof">{other ? "Inspect one image" : "Inspect one network"}</h2>
          <div className="console-tools">
            {task && <span>{showProof ? "Reviewer proof" : other ? `${familyLabel(other.family)} · ${words(other.difficulty)}` : "Clean model input"}</span>}
            {families.length > 0 && <button type="button" className="console-shuffle" onClick={changeFamily}>
              <span aria-hidden="true">⤮</span> Change image family</button>}
          </div>
        </div>
        {task && image ? <>
          {other ? <div className="console-variants" role="group" aria-label="Image view">
            {looks.map(([id, name]) => <button key={id} type="button" aria-pressed={look === id}
              onClick={() => { setLook(id); setShowProof(false); }}>{name}</button>)}
            <button type="button" onClick={shuffleTask} disabled={!siblings.length}>Another task</button>
          </div> : <div className="console-variants" role="group" aria-label="Diagram variant">
            {variants.map(([id, name]) => <button key={id} type="button" aria-pressed={variant === id}
              onClick={() => { setVariant(id); setShowProof(false); }}>{name}</button>)}
          </div>}
          <div className="console-image" id="hero-network">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img key={image} src={image} className={altered ? `look-${look}` : undefined} alt={showProof ? `${label}. ${task.explanation}` : `${label} diagram. ${task.question}`} />
          </div>
          <div className="console-footer">
            <div aria-live="polite">
              <strong>{showProof ? `Verified answer · ${task.referenceAnswer}` : (other ? task.question : "Can Computer A reach Server B?")}</strong>
              <p>{showProof ? task.explanation : altered ? "Display view only. Models were graded on the original image."
                : other ? `${words(other.questionType)}. Use only what the image shows.` : "Use only active connections."}</p>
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
