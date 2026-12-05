"use client";
import Link from "next/link";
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
  skill: string;
  experimentId: string;
  tasks: number;
  majorityBaseline: number;
  models: Record<string, Stats & { runId: string }>;
}

interface CrossFamilyReport {
  study: string;
  tasksPerCombination: number;
  gradeMismatches: number;
  rows: Row[];
  totals: Record<string, Stats>;
  skills: (Stats & { skill: string; model: string })[];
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

export function CrossFamilyScorecard() {
  const { data, error, loading, retry } = useBackend<CrossFamilyReport>("/studies/cross-family");
  if (loading) return <p role="status">Loading the cross-family study…</p>;
  if (error || !data) {
    return <section className="panel"><p role="alert">{error ?? "Cross-family results are unavailable."}
      {" "}<button className="choice" onClick={retry}>Reload</button></p></section>;
  }
  const models = Object.keys(data.totals);
  const skills = [...new Set(data.skills.map(item => item.skill))].sort();
  const stat = (skill: string, model: string) => data.skills.find(item => item.skill === skill && item.model === model);

  return <section className="panel space-y-4" aria-labelledby="cross-family">
    <h2 id="cross-family" className="text-xl font-semibold">Where do hosted models succeed or struggle across visual skills?</h2>
    <p>The same factory generated {data.rows.length} question types across {new Set(data.rows.map(row => row.family)).size} image
      families, {data.tasksPerCombination} frozen tasks each. Every reference comes from the family’s independent checker before any
      model answers. Each model received the clean image, question, assumptions and answer-format instruction. Unscorable replies and
      request failures are listed and excluded from the denominator. Saved grades that changed when rescored: {data.gradeMismatches}.</p>
    {models.length === 0 ? <p>No hosted run has completed yet.</p> : <>
      <div className="table-scroll"><table className="score-table">
        <thead><tr><th scope="col">Model</th><th scope="col">Correct / graded</th><th scope="col">Attempted</th></tr></thead>
        <tbody>{models.map(model => <tr key={model}><th scope="row">{modelLabel(model)}<small>{model}</small></th>
          <ScoreCell stats={data.totals[model]} /><td>{data.totals[model].attempted}</td></tr>)}</tbody>
      </table></div>
      <h3 className="font-semibold">By visual skill</h3>
      <div className="table-scroll"><table className="score-table">
        <thead><tr><th scope="col">Skill</th>{models.map(model => <th key={model} scope="col">{modelLabel(model)}</th>)}</tr></thead>
        <tbody>{skills.map(skill => <tr key={skill}><th scope="row">{skill}</th>
          {models.map(model => <ScoreCell key={model} stats={stat(skill, model)} />)}</tr>)}</tbody>
      </table></div>
      <details className="rounded-lg border border-border p-3">
        <summary>All {data.rows.length} question types, with the majority-answer baseline</summary>
        <p className="mt-2 text-sm text-muted">The baseline is how many tasks a model would get right by always giving the most common
          reference answer for that question type. Scores under 50% are highlighted. Open a question type to inspect each image, raw reply and proof.</p>
        <div className="table-scroll"><table className="score-table">
          <thead><tr><th scope="col">Family · question</th><th scope="col">Baseline</th>
            {models.map(model => <th key={model} scope="col">{modelLabel(model)}</th>)}</tr></thead>
          <tbody>{data.rows.map(row => <tr key={row.experimentId}>
            <th scope="row"><Link className="enlarge" href={`/experiments/${row.experimentId}`}>
              {familyLabels[row.family] ?? row.family} · {questionLabel(row.questionType)}</Link><small>{row.skill}</small></th>
            <td>{row.majorityBaseline}/{row.tasks}</td>
            {models.map(model => <ScoreCell key={model} stats={row.models[model]} />)}
          </tr>)}</tbody>
        </table></div>
      </details>
      <p className="text-sm">Four tasks per question type show where to look, not a stable ranking. The network study above uses a controlled
        16-diagram design for its main claim.</p>
    </>}
  </section>;
}
