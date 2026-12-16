import { IMAGE_FAMILIES } from "@/data/fixtures";

interface BalanceRow {
  family: string;
  questionType: string;
  tasks: number;
  distinctAnswers: number;
  topAnswer: string;
  topShare: number;
}

interface SplitFacts {
  tasks: number;
  questionTypes: number;
  difficulty: Record<string, number>;
  answerFormats: Record<string, number>;
  guessingFloor: number;
}

export interface DatasetCard {
  splits: Record<"train" | "seen" | "held-out", SplitFacts>;
  overlapWithTraining: Record<"seen" | "held-out", { images: number; data: number }>;
  droppedForOverlap: Record<string, number>;
  verification: { verified: number; solversAgreed: number; total: number; checkersByFamily: Record<string, string[]> };
  rejectedBatches: number;
  images: { count: number; megabytes: number };
  duplicatesInTraining: { images: number; data: number; where: Record<string, number> };
  trainBalance: BalanceRow[];
  lopsided: BalanceRow[];
  licence: Record<string, string>;
}

const familyLabels: Record<string, string> = Object.fromEntries(IMAGE_FAMILIES.map(family => [family.id, family.label]));
const label = (family: string): string => familyLabels[family] ?? family;
const pct = (value: number): string => `${Math.round(100 * value)}%`;
const isLopsided = (row: BalanceRow, lopsided: BalanceRow[]): boolean =>
  lopsided.some(other => other.family === row.family && other.questionType === row.questionType);

function Fact({ value, text }: { value: string; text: string }) {
  return <div className="rounded-lg border border-border p-3"><p className="text-2xl font-semibold">{value}</p><p className="text-sm">{text}</p></div>;
}

function Mix({ title, counts }: { title: string; counts: Record<string, number> }) {
  const total = Object.values(counts).reduce((sum, n) => sum + n, 0);
  return <p className="text-sm"><strong>{title}:</strong> {Object.entries(counts).map(([name, n]) => `${name} ${pct(n / total)}`).join(" · ")}</p>;
}

function BalanceTable({ rows, lopsided }: { rows: BalanceRow[]; lopsided: BalanceRow[] }) {
  return <div className="table-scroll"><table className="score-table">
    <caption>Bar: share of the most common answer. Dashed line: an even split across that question type’s answers.</caption>
    <thead><tr><th scope="col">Family · question type</th><th scope="col">Answers</th><th scope="col">Most common</th>
      <th scope="col">Share</th></tr></thead>
    <tbody>{rows.map(row => {
      const flagged = isLopsided(row, lopsided);
      return <tr key={`${row.family}-${row.questionType}`}>
        <th scope="row">{label(row.family)}<small>{row.questionType} · {row.tasks} tasks</small></th>
        <td>{row.distinctAnswers}</td>
        <td className="break-words">{row.topAnswer}</td>
        <td><span className="relative block h-3 rounded bg-[#E7ECF2]" role="img"
          aria-label={`${pct(row.topShare)} most common, even split ${pct(1 / row.distinctAnswers)}`}>
          <span className="absolute inset-y-0 left-0 rounded" style={{ width: pct(row.topShare), background: flagged ? "#D97706" : "#0F766E" }} />
          <span className="absolute inset-y-[-3px] border-l-2 border-dashed" style={{ left: pct(1 / row.distinctAnswers), borderColor: "#475569" }} />
        </span><small>{pct(row.topShare)}{flagged ? " · lopsided" : ""}</small></td>
      </tr>;
    })}</tbody>
  </table></div>;
}

export function TeachDatasetCard({ card }: { card: DatasetCard }) {
  const { verification: v, duplicatesInTraining: repeats, overlapWithTraining: overlap } = card;
  const leaks = overlap.seen.images + overlap.seen.data + overlap["held-out"].images + overlap["held-out"].data;
  const train = card.splits.train;
  return <section className="panel space-y-4" aria-labelledby="teach-card">
    <h2 id="teach-card" className="text-xl font-semibold">Dataset card: how clean is the training data?</h2>
    <p>Measured from the exported files, not from the generator’s claims. The same checks run again with
      {" "}<code>python -m backend.teach_card</code>.</p>
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
      <Fact value={`${v.solversAgreed.toLocaleString()}/${v.total.toLocaleString()}`} text="tasks where two independent solvers agreed on the answer" />
      <Fact value={String(leaks)} text={`test tasks sharing an image or data with training, after ${card.droppedForOverlap.seen ?? 0} were removed`} />
      <Fact value={`${repeats.images}/${train.tasks.toLocaleString()}`} text="training images that repeat another one; kept, as the split was frozen" />
      <Fact value={`${card.lopsided.length}/${train.questionTypes}`} text="question types where one answer is 20+ points above an even split" />
    </div>
    <Mix title="Training difficulty" counts={train.difficulty} />
    <Mix title="Answer formats" counts={train.answerFormats} />
    <p className="text-sm">Lopsided: {card.lopsided.map(row => `${label(row.family)} ${row.questionType} (“${row.topAnswer}” ${pct(row.topShare)})`).join("; ") || "none"}.
      {" "}Always giving that answer would score well there, so read those question types against their guessing floor.</p>
    <details className="rounded-lg border border-border p-3">
      <summary className="font-semibold">Answer balance for all {card.trainBalance.length} training question types</summary>
      <div className="mt-3"><BalanceTable rows={card.trainBalance} lopsided={card.lopsided} /></div>
    </details>
    <details className="rounded-lg border border-border p-3">
      <summary className="font-semibold">Which two solvers check each family</summary>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">{Object.entries(v.checkersByFamily).map(([family, pairs]) =>
        <li key={family}><strong>{label(family)}:</strong> {pairs.join("; ")}</li>)}</ul>
    </details>
    <ul className="list-disc space-y-1 pl-5 text-sm">
      {Object.values(card.licence).map(text => <li key={text}>{text}</li>)}
      <li>{card.images.count.toLocaleString()} PNG images, {card.images.megabytes} MB. {card.rejectedBatches} batches were rejected by the verifiers while generating.</li>
      <li>Each family has one drawing style, so a model can learn the style along with the skill. Tests use medium difficulty only.</li>
    </ul>
  </section>;
}
