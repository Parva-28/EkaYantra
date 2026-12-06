"use client";
import type { CSSProperties } from "react";
import { IMAGE_FAMILIES } from "@/data/fixtures";
import { modelLabel } from "@/lib/modelLabels";
import { useBackend } from "@/lib/useBackend";

interface Rate {
  n: number;
  of: number;
  rate: number | null;
  ci: [number, number] | null;
}

interface Cell {
  n: number;
  right: number;
  sameAnswer: boolean;
}

type SeeOrReason = Partial<Record<"both" | "misread" | "imageOnly" | "neither", number>> & { total: number };

interface ModelScore {
  model: string;
  tasks: number;
  accuracy: Rate;
  understanding: Rate;
  keptAnswer: Rate;
  followedChange: Rate;
  repeatedOldAnswer: Rate;
  noiseFloor: Rate;
  seeOrReason: SeeOrReason | null;
  cells: Record<string, Cell>;
}

interface UnderstandingReport {
  study: string;
  questionTypes: number;
  originals: number;
  redraws: { total: number; sameAnswer: number; changedAnswer: number };
  textFamilies: string[];
  models: ModelScore[];
}

const familyLabels: Record<string, string> = Object.fromEntries(IMAGE_FAMILIES.map(family => [family.id, family.label]));

function percent(rate: Rate): string {
  return rate.rate === null ? "n/a" : `${Math.round(100 * rate.rate)}%`;
}

function RateCell({ rate }: { rate: Rate }) {
  const ci = rate.ci ? ` · 95% CI ${Math.round(100 * rate.ci[0])}–${Math.round(100 * rate.ci[1])}%` : "";
  return <td>{percent(rate)}<small>{rate.n}/{rate.of}{ci}</small></td>;
}

function Bar({ label, rate, colour }: { label: string; rate: Rate; colour: string }) {
  const ci = rate.ci;
  return <div className="grid grid-cols-[7.5rem_1fr_3rem] items-center gap-2 text-sm">
    <span>{label}</span>
    <span className="relative h-4 rounded bg-[#E7ECF2]" role="img" aria-label={`${label} ${percent(rate)}, ${rate.n} of ${rate.of}`}>
      <span className="absolute inset-y-0 left-0 rounded" style={{ width: `${Math.round(100 * (rate.rate ?? 0))}%`, background: colour }} />
      {ci && <span className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-[#1F2937]"
        style={{ left: `${100 * ci[0]}%`, width: `${100 * (ci[1] - ci[0])}%` }} />}
    </span>
    <span className="text-right font-semibold">{percent(rate)}</span>
  </div>;
}

function heat(cell?: Cell): CSSProperties {
  if (!cell || !cell.n) return { background: "#F3F4F6", color: "#6B7280", textAlign: "center" };
  const share = cell.right / cell.n;
  // Orange for redraws that broke the model, through amber, to teal for redraws it handled.
  const colour = share >= 0.75 ? "#0F766E" : share >= 0.5 ? "#5EAAA0" : share >= 0.25 ? "#F2B36D" : "#C2410C";
  return { background: colour, color: share >= 0.75 || share < 0.25 ? "#FFFFFF" : "#1F2937", textAlign: "center" };
}

function Heatmap({ models }: { models: ModelScore[] }) {
  const keys = [...new Set(models.flatMap(model => Object.keys(model.cells)))].sort();
  if (!keys.length) return null;
  return <div className="table-scroll"><table className="score-table wide-scores" style={{ "--model-count": models.length } as CSSProperties}>
    <thead><tr><th scope="col">Family · redraw</th><th scope="col">Answer</th>
      {models.map(model => <th key={model.model} scope="col">{modelLabel(model.model)}</th>)}</tr></thead>
    <tbody>{keys.map(key => {
      const [family, label] = key.split("|");
      const same = models.find(model => model.cells[key])?.cells[key].sameAnswer;
      return <tr key={key}><th scope="row">{familyLabels[family] ?? family} · {label}</th>
        <td>{same ? "Kept" : "Changes"}</td>
        {models.map(model => {
          const cell = model.cells[key];
          return <td key={model.model} style={heat(cell)}>{cell?.n ? `${cell.right}/${cell.n}` : "—"}</td>;
        })}</tr>;
    })}</tbody>
  </table></div>;
}

function SeeOrReasonTable({ models, families }: { models: ModelScore[]; families: string[] }) {
  return <>
    <h3 className="font-semibold">Seeing or reasoning?</h3>
    <p className="text-sm">For {families.map(family => familyLabels[family] ?? family).join(", ")}, the same question was also asked
      with the image’s data written out as text and no image. A <em>misread</em> is right from the text but wrong from the image:
      the reasoning was there and the reading was not.</p>
    <div className="table-scroll"><table className="score-table">
      <thead><tr><th scope="col">Model</th><th scope="col">Right both ways</th><th scope="col">Misread the image</th>
        <th scope="col">Right only with the image</th><th scope="col">Wrong both ways</th></tr></thead>
      <tbody>{models.map(model => {
        const s = model.seeOrReason as SeeOrReason;
        return <tr key={model.model}><th scope="row">{modelLabel(model.model)}</th><td>{s.both ?? 0}</td>
          <td className={(s.misread ?? 0) > 0 ? "font-semibold text-[#B42318]" : undefined}>{s.misread ?? 0}</td>
          <td>{s.imageOnly ?? 0}</td><td>{s.neither ?? 0}</td></tr>;
      })}</tbody>
    </table></div>
  </>;
}

export function UnderstandingStudy() {
  const { data, error, loading, retry } = useBackend<UnderstandingReport>("/studies/understanding");
  if (loading) return <p role="status">Loading the Understanding study…</p>;
  if (error || !data) {
    return <section className="panel"><p role="alert">{error ?? "The Understanding study is unavailable."}
      {" "}<button className="choice" onClick={retry}>Reload</button></p></section>;
  }
  const scored = data.models.filter(model => model.tasks > 0);
  const split = data.models.filter(model => model.seeOrReason);

  return <section className="panel space-y-4" aria-labelledby="understanding">
    <h2 id="understanding" className="text-xl font-semibold">Does a right answer mean the model understood the image?</h2>
    <p>Each of the {data.originals} frozen cross-family tasks was redrawn by its own family renderer: {data.redraws.total} redraws
      across {data.questionTypes} question types. {data.redraws.sameAnswer} keep every fact and only change the layout or style, so the
      answer must stay the same. {data.redraws.changedAnswer} change one visible fact, so the answer must change. The verifiers check
      every redraw and set its key; no model output is used. <strong>Understanding</strong> counts a task only when the original and
      every redraw of it are answered correctly. The dark line on each bar is the 95% Wilson interval.</p>
    {scored.length === 0 ? <p>No model has completed the redraws yet.</p> : <>
      <div className="grid gap-4 md:grid-cols-2">{scored.map(model => <div key={model.model} className="space-y-2 rounded-lg border border-border p-3">
        <p className="font-semibold">{modelLabel(model.model)} <small className="font-normal text-muted">{model.tasks} tasks</small></p>
        <Bar label="Accuracy" rate={model.accuracy} colour="#94A3B8" />
        <Bar label="Understanding" rate={model.understanding} colour="#0F766E" />
        <p className="text-sm text-muted">Asking the same image again changed the answer {percent(model.noiseFloor)} of the time
          ({model.noiseFloor.n}/{model.noiseFloor.of}).</p>
      </div>)}</div>
      <div className="table-scroll"><table className="score-table">
        <thead><tr><th scope="col">Model</th><th scope="col">Kept answer</th><th scope="col">Followed the change</th>
          <th scope="col">Repeated the old answer</th><th scope="col">Noise floor</th></tr></thead>
        <tbody>{scored.map(model => <tr key={model.model}><th scope="row">{modelLabel(model.model)}<small>{model.model}</small></th>
          <RateCell rate={model.keptAnswer} /><RateCell rate={model.followedChange} />
          <RateCell rate={model.repeatedOldAnswer} /><RateCell rate={model.noiseFloor} /></tr>)}</tbody>
      </table></div>
      <p className="text-sm">Kept answer and followed the change count only redraws whose original the model got right. A model that
        repeats the old answer after a fact changed is answering from the question or habit, not from this image. Compare every gap
        with the noise floor before reading it as a finding.</p>
    </>}
    {split.length > 0 && <SeeOrReasonTable models={split} families={data.textFamilies} />}
    {scored.length > 0 && <details className="rounded-lg border border-border p-3" open>
      <summary>Which redraws break which models</summary>
      <p className="mt-2 text-sm text-muted">Each cell: redraws answered correctly out of those whose original the model answered
        correctly. Teal held up, orange broke. Four originals per question type, so read the pattern, not single cells.</p>
      <Heatmap models={scored} />
    </details>}
  </section>;
}
