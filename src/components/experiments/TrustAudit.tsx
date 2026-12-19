"use client";
import { modelLabel } from "@/lib/modelLabels";
import { useBackend } from "@/lib/useBackend";

type Outcome = Partial<Record<"correct" | "incorrect" | "unscorable", number>>;
type Pair = [passed: number, eligible: number];

interface RuleRow {
  name: string;
  correct: number;
  tasks: number;
  pairs: Record<"layout" | "criticalFailure" | "backupRoute", Pair>;
  date?: string;
  sameAsAlwaysYes?: boolean;
}

interface TrustAuditReport {
  stress: { cases: number; questionTypes: number; outcome: Record<"clean" | "tricky", Record<string, Outcome>>;
    falseAccepts: unknown[]; cleanRejected: unknown[] };
  replay: { replies: number; reproduced: number; changedCount: number };
  textOnly: { tasks: number; textOnly: number; majority: number } | null;
  benchmarkRules: { set: string; experiment: string; rows: RuleRow[] }[];
  humanCheck?: { items: number; agreed: number; kappa: number; graderOnlyCredit: number; formatRule: number;
    disagreements: unknown[] } | null;
}

const total = (outcomes: Record<string, Outcome>) =>
  Object.values(outcomes).reduce((sum, o) => sum + (o.correct ?? 0) + (o.incorrect ?? 0) + (o.unscorable ?? 0), 0);

function Fact({ value, text }: { value: string; text: string }) {
  return <div className="rounded-lg border border-border p-3"><p className="text-2xl font-semibold">{value}</p><p className="text-sm">{text}</p></div>;
}

function who(row: RuleRow): string {
  return row.name.startsWith("always ") ? `Rule: ${row.name}` : modelLabel(row.name);
}

const isRule = (row: RuleRow) => row.name.startsWith("always ");
const ruleKey = (row: RuleRow) => `${row.name}:${row.correct}:${row.pairs.criticalFailure.join("/")}`;

function RuleTable({ sets }: { sets: TrustAuditReport["benchmarkRules"] }) {
  // The rules score the same on every set when the sets share an answer pattern; then show them once.
  const ruleKeys = new Set(sets.flatMap(set => set.rows.filter(isRule).map(ruleKey)));
  const shared = sets.length > 0 && ruleKeys.size === sets[0].rows.filter(isRule).length;
  const rows = [
    ...(shared ? sets[0].rows.filter(isRule).map(row => ({ row, set: "every set" })) : []),
    ...sets.flatMap(set => set.rows.filter(row => !shared || !isRule(row)).map(row => ({ row, set: set.set }))),
  ];
  return <div className="table-scroll"><table className="score-table">
    <caption>Every saved run on the 16-diagram benchmark, next to two rules that never look at a picture.</caption>
    <thead><tr><th scope="col">Who answered</th><th scope="col">Diagram set</th><th scope="col">Correct</th>
      <th scope="col">Essential link fails (answer flips to No)</th></tr></thead>
    <tbody>{rows.map(({ row, set }, index) => {
      const [passed, eligible] = row.pairs.criticalFailure;
      return <tr key={`${index}-${row.name}`}>
        <th scope="row">{who(row)}{row.sameAsAlwaysYes && <small>graded exactly like “always Yes”</small>}</th>
        <td>{set}{row.date && <small>{row.date}</small>}</td>
        <td>{row.correct}/{row.tasks}</td>
        <td className={passed === eligible ? "text-[#0F766E]" : passed === 0 ? "text-[#B42318]" : undefined}>{passed}/{eligible} pairs</td>
      </tr>;
    })}</tbody>
  </table></div>;
}

function HumanCheck({ human }: { human: NonNullable<TrustAuditReport["humanCheck"]> }) {
  const others = human.disagreements.length - human.formatRule;
  return <div className="space-y-2">
    <h3 className="font-semibold">Does a person agree with the grader?</h3>
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
      <Fact value={`${human.agreed}/${human.items}`}
        text={`saved replies where a person, labelling blind, gave the same verdict as the grader (Cohen's kappa ${human.kappa.toFixed(2)})`} />
      <Fact value={`${human.graderOnlyCredit}`} text="times the grader gave a reply credit that the person withheld" />
    </div>
    <p>Of the {human.disagreements.length} disagreements, {human.formatRule} are replies the grader marked unscorable because
      they were not a bare answer{others > 0 ? `, and in ${others} the person gave credit the grader did not` : ""}. One person
      labelled the sheet once, so this is one rater&apos;s agreement, not a panel&apos;s.</p>
  </div>;
}

export function TrustAudit() {
  const { data } = useBackend<TrustAuditReport>("/studies/trust-audit");
  if (!data) return null;
  const { stress, replay, textOnly } = data;
  return <section className="panel space-y-4" aria-labelledby="trust-audit">
    <h2 id="trust-audit" className="text-xl font-semibold">Can the grader be trusted?</h2>
    <p>Every score on this site comes from one grader. We tried to fool it, replayed every saved grade, and compared the models
      with rules that never look at the picture. The same checks run again with <code>python -m backend.trust_audit</code>.</p>
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
      <Fact value={`${stress.falseAccepts.length}/${total(stress.outcome.tricky)}`}
        text={`tricky replies graded correct: hedges, two answers, “X or Y”, self-corrections, across all ${stress.questionTypes} question types`} />
      <Fact value={`${total(stress.outcome.clean) - stress.cleanRejected.length}/${total(stress.outcome.clean)}`}
        text="clean right answers graded correct (exact, lower case, full stop, extra spaces)" />
      <Fact value={`${replay.reproduced.toLocaleString()}/${replay.replies.toLocaleString()}`}
        text={`saved grades reproduced by grading every reply again; ${replay.changedCount} changed, in a test outside the published studies`} />
      {textOnly && <Fact value={`${textOnly.textOnly}/${textOnly.tasks}`}
        text={`answered from the question words alone, with no image: the same as always giving the most common answer (${textOnly.majority})`} />}
    </div>
    {data.humanCheck && <HumanCheck human={data.humanCheck} />}
    <h3 className="font-semibold">A score that looks good is not proof of reading</h3>
    <p>Twelve of the sixteen benchmark answers are Yes, so a rule that always says Yes scores 12/16 without opening a single
      image. The paired diagrams are what catch it: when an essential link fails the answer flips to No, and a constant answer
      cannot follow. A model whose replies are graded exactly like that rule is guessing, whatever its accuracy says.</p>
    <RuleTable sets={data.benchmarkRules} />
  </section>;
}
