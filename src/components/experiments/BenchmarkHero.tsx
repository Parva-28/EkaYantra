"use client";

import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import Link from "next/link";
import { IMAGE_FAMILIES } from "@/data/fixtures";
import { api } from "@/lib/backend";
import type { ExperimentRecord, ImageFamilyId, VisualTask } from "@/types/ekayantra";

const variants = [
  ["essential-failure", "Essential link down"],
  ["backup-failure", "Backup available"],
  ["original", "Original"],
  ["rearranged", "Rearranged"],
] as const;

type Variant = (typeof variants)[number][0];

/** The same task data redrawn in a way that suits its family, then verified again. */
interface TaskView {
  id: string;
  label: string;
  note: string;
  image: string;
  question: string;
  answer: string;
  sameAnswer: boolean;
}

const NETWORK: ImageFamilyId = "network-diagrams";
const ORIGINAL = "original";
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
  const [viewId, setViewId] = useState<string>(ORIGINAL);
  const [loaded, setLoaded] = useState<{ taskId: string; views: TaskView[] }>();
  const showcase = library.filter(item => item.family !== NETWORK && item.questionImage && item.verificationStatus === "verified");
  const families = [...new Set(showcase.map(item => item.family))];
  const other = family === NETWORK ? undefined : showcase.find(item => item.id === otherId) ?? showcase.find(item => item.family === family);
  const task = other ?? tasks.find(item => item.comparison?.setIndex === 0 && item.comparison.variant === variant);
  const otherTaskId = other?.id;

  useEffect(() => {
    if (!otherTaskId) return;
    let live = true;
    api<{ views: TaskView[] }>(`/tasks/${otherTaskId}/views`)
      .then(body => { if (live) setLoaded({ taskId: otherTaskId, views: body.views }); })
      .catch(() => { if (live) setLoaded({ taskId: otherTaskId, views: [] }); });
    return () => { live = false; };
  }, [otherTaskId]);

  const views = loaded && loaded.taskId === otherTaskId ? loaded.views : [];
  const viewsPending = Boolean(otherTaskId) && loaded?.taskId !== otherTaskId;
  const view = other ? views.find(item => item.id === viewId) : undefined;
  // A redrawn view has no proof image of its own, so its proof is the answer and the note.
  const image = view?.image ?? (showProof ? task?.explanationImage : task?.questionImage);
  const label = other ? familyLabel(other.family) : variants.find(([id]) => id === variant)?.[1];
  const resetView = () => { setShowProof(false); setViewId(ORIGINAL); };
  const changeFamily = () => {
    const choices = [NETWORK, ...families].filter(id => id !== family);
    const next = pick(choices);
    setFamily(next); resetView();
    setOtherId(next === NETWORK ? undefined : pick(showcase.filter(item => item.family === next)).id);
  };
  const siblings = showcase.filter(item => item.family === family && item.id !== other?.id);
  const shuffleTask = () => {
    if (siblings.length) { setOtherId(pick(siblings).id); resetView(); }
  };
  const chooseView = (id: string) => {
    setViewId(id); setShowProof(false);
  };
  const href = experiment && `/experiments/${experiment.id}`;
  const buttonCount = other ? views.length + 2 : variants.length;
  const question = view?.question ?? task?.question;
  const answer = view?.answer ?? task?.referenceAnswer;
  const proofText = view
    ? `${view.note} Both verifiers agreed on this answer for the redrawn image.`
    : task?.explanation;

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
          {other ? <div className="console-variants console-redraws" role="group" aria-label="Redraw this image"
            style={{ "--redraw-count": buttonCount } as CSSProperties}>
            <button type="button" aria-pressed={!view} onClick={() => chooseView(ORIGINAL)}>Original</button>
            {views.map(item => <button key={item.id} type="button" aria-pressed={view?.id === item.id}
              onClick={() => chooseView(item.id)}>{item.label}</button>)}
            <button type="button" onClick={shuffleTask} disabled={!siblings.length}>Another task</button>
          </div> : <div className="console-variants" role="group" aria-label="Diagram variant">
            {variants.map(([id, name]) => <button key={id} type="button" aria-pressed={variant === id}
              onClick={() => { setVariant(id); setShowProof(false); }}>{name}</button>)}
          </div>}
          <div className="console-image" id="hero-network">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img key={image} src={image} alt={showProof ? `${label}. ${task.explanation}` : `${label} diagram. ${question}`} />
          </div>
          <div className="console-footer">
            <div aria-live="polite">
              <strong>{showProof ? `Verified answer · ${answer}` : (other ? question : "Can Computer A reach Server B?")}</strong>
              <p>{showProof ? proofText
                : view ? `${view.note} Redrawn from the task data and checked again by both verifiers. Models are graded on redraws like this in the Understanding study on the Method page.`
                : other ? (viewsPending ? "Preparing redraws from the task data…"
                  : `${words(other.questionType)}. Use only what the image shows.`)
                : "Use only active connections."}</p>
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
