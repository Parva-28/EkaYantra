"use client";
import Link from "next/link";
import { useBackend } from "@/lib/useBackend";
import { modelLabel } from "@/lib/modelLabels";
import { IMAGE_FAMILIES } from "@/data/fixtures";

interface Stats {
  correct: number;
  graded: number;
}

interface Row {
  family: string;
  group: string;
  models: Record<string, Stats>;
}

interface StudyReport {
  rows: Row[];
  totals: Record<string, Stats>;
}

const MIN_GRADED = 20;

function percent(stats: Stats): number {
  return stats.graded ? (100 * stats.correct) / stats.graded : 0;
}

function pool(items: Stats[]): Stats {
  return items.reduce((sum, item) => ({ correct: sum.correct + item.correct, graded: sum.graded + item.graded }), { correct: 0, graded: 0 });
}

// Models and rows to compare, so a partly run model is never ranked against a complete one. Candidates are the most-covered
// k models for each k; each needs enough shared graded answers, and the one covering the most (models x rows) wins.
function sharedRows(report: StudyReport | undefined) {
  const rows = report?.rows ?? [];
  const totals = report?.totals ?? {};
  const ordered = Object.keys(totals).sort((a, b) => totals[b].graded - totals[a].graded);
  let best: { models: string[]; rows: Row[] } = { models: [], rows: [] };
  let bestScore = 0;
  for (let size = ordered.length; size > 0; size--) {
    const models = ordered.slice(0, size);
    const shared = rows.filter(row => models.every(model => row.models?.[model]?.graded));
    const enough = shared.length > 0 && models.every(model => pool(shared.map(row => row.models[model])).graded >= MIN_GRADED);
    if (enough && size * shared.length > bestScore) {
      best = { models, rows: shared };
      bestScore = size * shared.length;
    }
  }
  return best;
}

export function FindingsCard() {
  const cross = useBackend<StudyReport>("/studies/cross-family");
  const sweep = useBackend<StudyReport>("/studies/difficulty-sweep");
  if (!cross.data?.rows || !cross.data.totals) return null;

  const all = cross.data;
  const common = sharedRows(all);
  if (common.models.length === 0) return null;

  const perModel = common.models.map(model => ({ model, stats: pool(common.rows.map(row => row.models[model])) }))
    .sort((a, b) => percent(b.stats) - percent(a.stats));
  const groups = [...new Set(common.rows.map(row => row.group))];
  const skills = groups.map(group => ({
    group, stats: pool(common.rows.filter(row => row.group === group).flatMap(row => common.models.map(model => row.models[model]))),
  })).filter(item => item.stats.graded >= MIN_GRADED).sort((a, b) => percent(a.stats) - percent(b.stats));

  const sweepCommon = sharedRows(sweep.data);
  const level = (name: string) => pool(sweepCommon.rows.filter(row => row.group === name).flatMap(row => sweepCommon.models.map(model => row.models[model])));
  const easy = level("Easy"), hard = level("Hard");

  const best = perModel[0], worst = perModel.at(-1)!;
  const tiles: [string, string, string][] = [
    [`${all.rows.length} question types`, `${new Set(all.rows.map(row => row.family)).size} of ${IMAGE_FAMILIES.length} image families`,
      "Every reference checked independently of the model"],
  ];
  if (perModel.length > 1) {
    tiles.push([`${Math.round(percent(best.stats))}% to ${Math.round(percent(worst.stats))}%`,
      `${perModel.length} models on the same ${common.rows.length} question types`,
      `${modelLabel(best.model)} led; ${modelLabel(worst.model)} trailed`]);
  }
  if (skills.length > 1) {
    const low = skills[0], high = skills.at(-1)!;
    tiles.push([`${Math.round(percent(low.stats))}% on ${low.group.toLowerCase()}`, "Hardest skill, models pooled",
      `${high.group} was easiest at ${Math.round(percent(high.stats))}%`]);
  }
  if (easy.graded >= MIN_GRADED && hard.graded >= MIN_GRADED) {
    tiles.push([`${Math.round(percent(easy))}% easy → ${Math.round(percent(hard))}% hard`, "Difficulty sweep, models pooled",
      "Harder means more structure or a smaller visual margin"]);
  }

  return <section className="panel space-y-3" aria-labelledby="key-findings">
    <div className="page-heading">
      <h2 id="key-findings" className="text-xl font-semibold">Key findings from the saved studies</h2>
      <Link className="secondary-action" href="/method">See the evidence</Link>
    </div>
    <ul className="findings-grid">
      {tiles.map(([headline, label, detail]) => <li key={label} className="findings-tile">
        <strong>{headline}</strong><span>{label}</span><small>{detail}</small>
      </li>)}
    </ul>
    <p className="text-sm">Models are compared only on question types all of them have finished. Small samples show where to look, not a stable
      ranking. Open Method for denominators, unscorable replies and every question type.</p>
  </section>;
}
