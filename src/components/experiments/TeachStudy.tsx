"use client";
import { IMAGE_FAMILIES } from "@/data/fixtures";
import { useBackend } from "@/lib/useBackend";
import { type DatasetCard, TeachDatasetCard } from "@/components/experiments/TeachDatasetCard";

interface Summary {
  n: number;
  correct: number;
  unscorable: number;
  accuracy: number | null;
  interval: [number, number];
}

interface Habit {
  reply: string;
  share: number;
  unscorable: number;
}

interface Comparison {
  base: Summary;
  tuned: Summary;
  habits?: { base: Habit; tuned: Habit };
}

interface Reading {
  threshold: number;
  families: number;
  fixedBase: number;
  fixedTuned: number;
  neverInFormat: string[];
}

interface SplitResult extends Comparison {
  test: { baseOnly: number; tunedOnly: number; p: number };
  floor?: number | null;
  families?: Record<string, Comparison>;
  reading?: Reading;
}

type SplitName = "seen" | "held-out" | "real-charts";

interface Example {
  id: string;
  change: "gain" | "loss";
  family: string;
  question: string;
  answer: string;
  baseReply: string;
  tunedReply: string;
  image: string;
}

interface Training {
  gpu: string | null;
  minutes: number | null;
  lora: { r?: number; lora_alpha?: number } | null;
  settings: { epochs?: number; lr?: number; batch?: number; accum?: number } | null;
  loss: [number, number][];
}

interface Preregistration {
  hypothesis: string;
  primary: string;
  success: string;
  harm: string;
  null: string;
  scoring: string;
}

interface TeachReport {
  status: "pending" | "graded";
  model: string;
  created: string;
  fingerprint: string;
  counts: Record<SplitName | "train", number>;
  heldOutFamilies: string[];
  trainedFamilies: string[];
  chartqa: { sample: number; questions: string };
  preregistration: Preregistration;
  results?: Partial<Record<SplitName, SplitResult>>;
  verdict?: { transfer: boolean | null; harm: boolean | null; summary: string };
  examples?: Example[];
  training?: Training | null;
  datasetCard?: DatasetCard;
}

const familyLabels: Record<string, string> = Object.fromEntries(IMAGE_FAMILIES.map(family => [family.id, family.label]));
const label = (family: string): string => familyLabels[family] ?? family;
const pct = (value: number | null): string => value === null ? "n/a" : `${Math.round(100 * value)}%`;
const pValue = (p: number): string => p < 0.001 ? "p < 0.001" : `p = ${p.toPrecision(2)}`;

const SPLITS: { id: SplitName; title: string; note: string }[] = [
  { id: "held-out", title: "Held-out families", note: "Never trained on. The claim rests on this one." },
  { id: "seen", title: "Trained families, new pictures", note: "Same families, new seeds. Expected to rise." },
  { id: "real-charts", title: "Real charts (ChartQA)", note: "Human-written questions on real published charts." },
];

const BASE = "#94A3B8";
const TUNED = "#0F766E";

function points(result: Comparison): number {
  return 100 * ((result.tuned.accuracy ?? 0) - (result.base.accuracy ?? 0));
}

function Bar({ name, summary, colour, floor }: { name: string; summary: Summary; colour: string; floor?: number | null }) {
  const [low, high] = summary.interval;
  return <div className="grid grid-cols-[4rem_1fr_3rem] items-center gap-2 text-sm">
    <span>{name}</span>
    <span className="relative h-4 rounded bg-[#E7ECF2]" role="img"
      aria-label={`${name} ${pct(summary.accuracy)}, ${summary.correct} of ${summary.n}, 95% interval ${pct(low)} to ${pct(high)}`}>
      <span className="absolute inset-y-0 left-0 rounded" style={{ width: `${100 * (summary.accuracy ?? 0)}%`, background: colour }} />
      <span className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-[#1F2937]" style={{ left: `${100 * low}%`, width: `${100 * (high - low)}%` }} />
      {floor != null && <span className="absolute inset-y-[-3px] border-l-2 border-dashed" style={{ left: `${100 * floor}%`, borderColor: "#D97706" }} />}
    </span>
    <span className="text-right font-semibold">{pct(summary.accuracy)}</span>
  </div>;
}

function SplitCard({ title, note, result }: { title: string; note: string; result: SplitResult }) {
  const change = points(result);
  return <div className="space-y-2 rounded-lg border border-border p-3">
    <p className="font-semibold">{title} <small className="font-normal text-muted">{result.base.n} tasks</small></p>
    <p className="text-sm text-muted">{note}</p>
    <Bar name="Base" summary={result.base} colour={BASE} floor={result.floor} />
    <Bar name="Tuned" summary={result.tuned} colour={TUNED} floor={result.floor} />
    <p className="text-sm"><strong>{change >= 0 ? "+" : ""}{change.toFixed(1)} points</strong> · McNemar {pValue(result.test.p)}
      {" "}· {result.test.tunedOnly} newly right, {result.test.baseOnly} newly wrong</p>
    {result.floor != null && <p className="text-sm text-muted">Dashed line: {pct(result.floor)}, the score of always giving each
      question type’s most common answer.</p>}
  </div>;
}

function habitText(habit: Habit): string {
  return `“${habit.reply}” ${pct(habit.share)}`;
}

function ReadingNote({ held, seen }: { held: Reading; seen?: Reading }) {
  return <div className="space-y-1 text-sm">
    <h3 className="font-semibold">What the replies show</h3>
    <p>On {held.fixedBase} of {held.families} held-out families the base model gave one reply to at least {pct(held.threshold)} of
      the questions; after fine-tuning, {held.fixedTuned} of {held.families}. A model that gives the same answer to most questions
      is guessing, not reading the picture, so its score there mostly reflects which answer it settled on.
      {seen && <> On the trained families, by contrast, that fell from {seen.fixedBase} of {seen.families} to {seen.fixedTuned}:
        there it learned to read the pictures.</>}</p>
    {held.neverInFormat.length > 0 && <p>Every reply on {held.neverInFormat.map(label).join(", ")} ignored the requested answer
      format, so {held.neverInFormat.length === 1 ? "that family scores" : "those families score"} zero for both models and
      cannot move either way.</p>}
  </div>;
}

function FamilyTable({ families }: { families: Record<string, Comparison> }) {
  return <div className="table-scroll"><table className="score-table">
    <caption>Held-out families, one per visual skill. About 30 tasks each, so single rows are noisy.</caption>
    <thead><tr><th scope="col">Family</th><th scope="col">Base</th><th scope="col">Tuned</th><th scope="col">Change</th>
      <th scope="col">Most common reply, base → tuned</th></tr></thead>
    <tbody>{Object.entries(families).map(([family, entry]) => {
      const change = points(entry);
      return <tr key={family}><th scope="row">{label(family)}</th>
        <td>{pct(entry.base.accuracy)}<small>{entry.base.correct}/{entry.base.n}</small></td>
        <td>{pct(entry.tuned.accuracy)}<small>{entry.tuned.correct}/{entry.tuned.n}</small></td>
        <td className={change > 0 ? "text-[#0F766E]" : change < 0 ? "text-[#B42318]" : undefined}>
          {change >= 0 ? "+" : ""}{change.toFixed(0)} pts</td>
        <td>{entry.habits ? <>{habitText(entry.habits.base)} → {habitText(entry.habits.tuned)}</> : "–"}</td></tr>;
    })}</tbody>
  </table></div>;
}

function LossCurve({ loss }: { loss: [number, number][] }) {
  if (loss.length < 2) return null;
  const width = 320, height = 90;
  const steps = loss.map(([step]) => step), values = loss.map(([, value]) => value);
  const [x0, x1] = [Math.min(...steps), Math.max(...steps)];
  const [y0, y1] = [Math.min(...values), Math.max(...values)];
  const path = loss.map(([step, value]) =>
    `${(width * (step - x0)) / (x1 - x0 || 1)},${height - (height * (value - y0)) / (y1 - y0 || 1)}`).join(" ");
  return <figure className="space-y-1">
    <svg viewBox={`-4 -4 ${width + 8} ${height + 8}`} className="h-24 w-full max-w-sm" role="img"
      aria-label={`Training loss fell from ${values[0].toFixed(2)} to ${values[values.length - 1].toFixed(2)} over ${x1} steps`}>
      <polyline points={path} fill="none" stroke={TUNED} strokeWidth="2" />
    </svg>
    <figcaption className="text-sm text-muted">Training loss on the answer tokens: {values[0].toFixed(2)} → {values[values.length - 1].toFixed(2)}
      {" "}over {x1} steps.</figcaption>
  </figure>;
}

function Examples({ examples }: { examples: Example[] }) {
  if (!examples.length) return null;
  return <details className="rounded-lg border border-border p-3" open>
    <summary className="font-semibold">Held-out tasks where fine-tuning changed the result</summary>
    <p className="mt-2 text-sm text-muted">Picked automatically, one per family: the first tasks the tuned model newly got right, and
      the first it newly got wrong. Each image is the verified task the model saw.</p>
    <div className="mt-3 grid gap-4 md:grid-cols-2 xl:grid-cols-3">{examples.map(example =>
      <article key={example.id} className="space-y-2 rounded-lg border border-border p-3">
        <p className="text-sm font-semibold">{label(example.family)}
          <span className={`ml-2 rounded px-1.5 py-0.5 text-xs ${example.change === "gain" ? "bg-[#DDF3EF] text-[#0F5E57]" : "bg-[#FDE7E4] text-[#9B1C12]"}`}>
            {example.change === "gain" ? "Newly right" : "Newly wrong"}</span></p>
        {/* eslint-disable-next-line @next/next/no-img-element -- saved task images are served as static files */}
        <img src={example.image} alt={`${label(example.family)} task image`} className="w-full rounded border border-border" loading="lazy" />
        <p className="text-sm">{example.question}</p>
        <dl className="grid grid-cols-[6rem_1fr] gap-x-2 text-sm">
          <dt className="text-muted">Answer key</dt><dd className="font-semibold">{example.answer}</dd>
          <dt className="text-muted">Base said</dt><dd>{example.baseReply || "(nothing)"}</dd>
          <dt className="text-muted">Tuned said</dt><dd>{example.tunedReply || "(nothing)"}</dd>
        </dl>
      </article>)}</div>
  </details>;
}

function Rule({ report }: { report: TeachReport }) {
  const pre = report.preregistration;
  return <section className="panel space-y-3" aria-labelledby="teach-rule">
    <h2 id="teach-rule" className="text-xl font-semibold">The rule, fixed before training</h2>
    <p>{pre.hypothesis}</p>
    <ul className="list-disc space-y-1 pl-5 text-sm">
      <li><strong>Success:</strong> {pre.success}</li>
      <li><strong>Harm:</strong> {pre.harm}</li>
      <li><strong>Otherwise:</strong> {pre.null}</li>
      <li><strong>Scoring:</strong> {pre.scoring}</li>
    </ul>
    <p className="text-sm text-muted">Written to <code>benchmarks/teach-v1.json</code> on {report.created} with split fingerprint
      {" "}<code className="break-all">{report.fingerprint.slice(0, 16)}…</code>, and committed before the full training run started.</p>
  </section>;
}

function Split({ report }: { report: TeachReport }) {
  return <section className="panel space-y-3" aria-labelledby="teach-split">
    <h2 id="teach-split" className="text-xl font-semibold">What the model trained on, and what it was tested on</h2>
    <div className="grid gap-3 md:grid-cols-3 text-sm">
      <div className="rounded-lg border border-border p-3"><p className="text-2xl font-semibold">{report.counts.train.toLocaleString()}</p>
        <p>verified training tasks from {report.trainedFamilies.length} families, easy to hard</p></div>
      <div className="rounded-lg border border-border p-3"><p className="text-2xl font-semibold">{report.counts["held-out"]}</p>
        <p>test tasks from {report.heldOutFamilies.length} families it never saw: {report.heldOutFamilies.map(label).join(", ")}</p></div>
      <div className="rounded-lg border border-border p-3"><p className="text-2xl font-semibold">{report.chartqa.sample}</p>
        <p>real ChartQA charts with {report.chartqa.questions} questions, to catch harm outside the factory’s style</p></div>
    </div>
    <p className="text-sm text-muted">Plus {report.counts.seen} new-seed tests from the trained families. Any test task whose data or
      picture also appears in training was removed before the split was frozen.</p>
  </section>;
}

function Verdict({ verdict }: { verdict: NonNullable<TeachReport["verdict"]> }) {
  const tone = verdict.transfer ? "transfer" : verdict.harm ? "harm" : "null";
  return <p className="teach-verdict" data-tone={tone} role="status">{verdict.summary}</p>;
}

export function TeachStudy() {
  const { data, error, loading, retry } = useBackend<TeachReport>("/studies/teach");
  if (loading) return <p role="status">Loading the Teach a Model study…</p>;
  if (error || !data) {
    return <section className="panel"><p role="alert">{error ?? "The Teach a Model study is unavailable."}
      {" "}<button className="choice" onClick={retry}>Reload</button></p></section>;
  }
  const results = data.results ?? {};
  const held = results["held-out"];

  return <div className="space-y-7">
    <header className="page-heading"><div>
      <p className="section-label">Teach a Model · LoRA fine-tune of SmolVLM-500M on a free Kaggle GPU</p>
      <h1>Can verified synthetic tasks teach a small model to read pictures it never trained on?</h1>
      <p>Every answer in the training data was checked by two independent solvers. If the factory’s data is good, a small model
        trained on it should improve on new kinds of images too, not just memorise the ones it saw.</p>
    </div></header>

    {data.status === "pending" ? <section className="panel space-y-2" role="status">
      <h2 className="text-xl font-semibold">Training is running</h2>
      <p>The fine-tune runs on a free Kaggle T4 GPU. When it finishes, its answers are graded here by the same grader as every other
        study, and the result is reported whichever way it goes.</p>
    </section> : <section className="panel space-y-4" aria-labelledby="teach-results">
      <h2 id="teach-results" className="text-xl font-semibold">Results</h2>
      {data.verdict && <Verdict verdict={data.verdict} />}
      <div className="grid gap-4 xl:grid-cols-3">{SPLITS.filter(split => results[split.id]).map(split =>
        <SplitCard key={split.id} title={split.title} note={split.note} result={results[split.id] as SplitResult} />)}</div>
      <p className="text-sm text-muted">Base and tuned answered exactly the same tasks. The thin line on each bar is the 95% Wilson
        interval. Unscorable replies count as wrong.</p>
      {held?.families && <FamilyTable families={held.families} />}
      {held?.reading && <ReadingNote held={held.reading} seen={(results.seen as SplitResult | undefined)?.reading} />}
      {data.examples && <Examples examples={data.examples} />}
      {data.training && <div className="grid gap-4 md:grid-cols-2">
        <LossCurve loss={data.training.loss} />
        <ul className="list-disc space-y-1 pl-5 text-sm">
          <li>{data.training.gpu ?? "GPU not recorded"}, {data.training.minutes ?? "?"} minutes of training</li>
          <li>LoRA rank {data.training.lora?.r ?? "?"}, alpha {data.training.lora?.lora_alpha ?? "?"}; about 1.9% of the weights trained</li>
          <li>{data.training.settings?.epochs ?? "?"} epoch, learning rate {data.training.settings?.lr ?? "?"}, effective batch
            {" "}{(data.training.settings?.batch ?? 0) * (data.training.settings?.accum ?? 0) || "?"}</li>
          <li>Loss counted on the answer only, not the question</li>
        </ul>
      </div>}
    </section>}

    <Rule report={data} />
    <Split report={data} />
    {data.datasetCard && <TeachDatasetCard card={data.datasetCard} />}
  </div>;
}
