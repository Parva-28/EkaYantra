"use client";
import Link from "next/link";
import type { CSSProperties, ReactNode } from "react";
import { IMAGE_FAMILIES, QUESTION_TYPE_META } from "@/data/fixtures";
import { useBackend } from "@/lib/useBackend";
import { modelLabel } from "@/lib/modelLabels";
import type { QuestionType } from "@/types/ekayantra";

interface Stats {
  correct: number;
  graded: number;
  unscorable: number;
  error: number;
  attempted: number;
}

interface Row {
  family: string;
  questionType: string;
  difficulty: string;
  group: string;
  experimentId: string;
  tasks: number;
  majorityBaseline: number;
  models: Record<string, Stats & { runId: string }>;
}

interface StudyReport {
  study: string;
  title: string;
  groupLabel: string;
  tasksPerCombination: number;
  gradeMismatches: number;
  rows: Row[];
  totals: Record<string, Stats>;
  groups: (Stats & { group: string; model: string })[];
  notes?: string[];
  baseline?: { correct: number; tasks: number };
}

interface StudyScorecardProps {
  slug: "cross-family" | "difficulty-sweep";
  heading: string;
  intro: ReactNode;
}

const familyLabels = Object.fromEntries(IMAGE_FAMILIES.map(family => [family.id, family.label]));

function questionLabel(kind: string): string {
  return QUESTION_TYPE_META[kind as QuestionType]?.label ?? kind;
}

function score(stats?: Stats): string {
  if (!stats) return "Not run";
  if (!stats.graded) return "No graded reply";
  return `${stats.correct}/${stats.graded} · ${Math.round((100 * stats.correct) / stats.graded)}%`;
}

function ScoreCell({ stats }: { stats?: Stats }) {
  const weak = stats && stats.graded > 0 && stats.correct / stats.graded < 0.5;
  return <td className={weak ? "font-semibold text-[#B42318]" : undefined}>
    {score(stats)}
    {stats && stats.unscorable + stats.error > 0 && <small>{stats.unscorable} unscorable · {stats.error} failed</small>}
  </td>;
}

export function StudyScorecard({ slug, heading, intro }: StudyScorecardProps) {
  const { data, error, loading, retry } = useBackend<StudyReport>(`/studies/${slug}`);
  if (loading) return <p role="status">Loading the saved study…</p>;
  if (error || !data) {
    return <section className="panel"><p role="alert">{error ?? "Saved study results are unavailable."}
      {" "}<button className="choice" onClick={retry}>Reload</button></p></section>;
  }
  const models = Object.keys(data.totals ?? {});
  const groupStats = data.groups ?? [];
  const groups = [...new Set(groupStats.map(item => item.group))];
  const stat = (group: string, model: string) => groupStats.find(item => item.group === group && item.model === model);
  const sweep = data.groupLabel === "By difficulty";

  return <section className="panel space-y-4" aria-labelledby={slug}>
    <h2 id={slug} className="text-xl font-semibold">{heading}</h2>
    <p>{intro} Every reference comes from the family’s independent checker before any model answers. Each model received the
      clean image, question, assumptions and answer-format instruction. Unscorable replies and request failures are listed and
      excluded from the denominator. Saved grades that changed when rescored: {data.gradeMismatches}.</p>
    {models.length === 0 ? <p>No run has completed yet.</p> : <>
      <div className="table-scroll"><table className="score-table">
        <thead><tr><th scope="col">Model</th><th scope="col">Correct / graded</th><th scope="col">Correct / all attempted</th></tr></thead>
        <tbody>{models.map(model => {
          const totals = data.totals[model];
          return <tr key={model}><th scope="row">{modelLabel(model)}<small>{model}</small></th>
            <ScoreCell stats={totals} />
            <td>{totals.correct}/{totals.attempted} · {Math.round((100 * totals.correct) / Math.max(1, totals.attempted))}%
              {totals.unscorable > 0 && <small>{totals.unscorable} unscorable counted as not correct</small>}</td></tr>;
        })}</tbody>
      </table></div>
      {data.baseline && <p className="text-sm">Always giving the most common answer in each cell would score {data.baseline.correct}/{data.baseline.tasks}
        {" "}({Math.round((100 * data.baseline.correct) / data.baseline.tasks)}%). Compare each model with that line, and prefer the
        all-attempted column when many replies were unscorable.</p>}
      <h3 className="font-semibold">{data.groupLabel}</h3>
      <div className="table-scroll"><table className="score-table wide-scores" style={{ "--model-count": models.length } as CSSProperties}>
        <thead><tr><th scope="col">{sweep ? "Difficulty" : "Skill"}</th>
          {models.map(model => <th key={model} scope="col">{modelLabel(model)}</th>)}</tr></thead>
        <tbody>{groups.map(group => <tr key={group}><th scope="row">{group}</th>
          {models.map(model => <ScoreCell key={model} stats={stat(group, model)} />)}</tr>)}</tbody>
      </table></div>
      <details className="rounded-lg border border-border p-3">
        <summary>All {data.rows.length} cells, with the majority-answer baseline</summary>
        <p className="mt-2 text-sm text-muted">The baseline is how many tasks a model would get right by always giving the most common
          reference answer in that cell. Scores under 50% are highlighted. Open a row to inspect each image, raw reply and proof.</p>
        <div className="table-scroll"><table className="score-table wide-scores" style={{ "--model-count": models.length } as CSSProperties}>
          <thead><tr><th scope="col">Family · question</th><th scope="col">Baseline</th>
            {models.map(model => <th key={model} scope="col">{modelLabel(model)}</th>)}</tr></thead>
          <tbody>{data.rows.map(row => <tr key={row.experimentId}>
            <th scope="row"><Link className="enlarge" href={`/experiments/${row.experimentId}`}>
              {familyLabels[row.family] ?? row.family} · {questionLabel(row.questionType)}{sweep ? ` · ${row.difficulty}` : ""}</Link>
              <small>{row.group}</small></th>
            <td>{row.majorityBaseline}/{row.tasks}</td>
            {models.map(model => <ScoreCell key={model} stats={row.models[model]} />)}
          </tr>)}</tbody>
        </table></div>
      </details>
      <p className="text-sm">{data.tasksPerCombination} tasks per cell show where to look, not a stable ranking.</p>
      {(data.notes ?? []).map(note => <p key={note} className="text-sm">{note}</p>)}
    </>}
  </section>;
}
