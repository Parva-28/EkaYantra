"use client";
import { useState } from "react";
import { api } from "@/lib/backend";
import { useBackend } from "@/lib/useBackend";

interface Difference {
  field: string;
  label: string;
  expected?: unknown;
  actual?: unknown;
}

interface TaskRow {
  setIndex: number | null;
  variant: string | null;
  taskId: string | null;
  result: string;
  expectedImageSha256?: string | null;
  regeneratedImageSha256?: string | null;
  baselineImageSha256?: string | null;
  proofMatched?: boolean;
  differences: Difference[];
}

export interface ReproducibilityRecord {
  id: string;
  status: "verified" | "mismatch" | "incomplete" | "error";
  startedAt: string;
  finishedAt: string;
  configuration: { seed?: string; difficulty?: string; sets?: number; generatorVersion?: string; inputFingerprint?: string; generator: string };
  environment: { python: string; pillow: string; networkx: string };
  counts: { expectedTasks: number; regeneratedTasks?: number; imagesMatched?: number; tasksMatched?: number; baselineImagesMatched?: number; proofImagesMatched?: number };
  manifest?: { path: string; matched: boolean } | null;
  fingerprintMatched?: boolean;
  missing: string[];
  error?: string;
  tasks: TaskRow[];
}

const variantNames: Record<string, string> = {
  original: "Original", rearranged: "Rearranged", "essential-failure": "Essential link failure", "backup-failure": "Backup route survives",
};
const short = (hash?: string | null) => (hash ? hash.slice(0, 12) : "—");

function show(value: unknown) {
  if (value === null || value === undefined) return "none";
  const text = typeof value === "string" ? value : JSON.stringify(value);
  return text.length > 64 ? `${text.slice(0, 12)}…` : text;
}

export function ReproducibilityPanel({ experimentId, seed, sets, taskCount, generatorVersion }: {
  experimentId: string;
  seed?: string;
  sets?: number;
  taskCount: number;
  generatorVersion?: string;
}) {
  const saved = useBackend<{ latest: ReproducibilityRecord | null }>(`/experiments/${experimentId}/reproducibility`);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fresh, setFresh] = useState<ReproducibilityRecord | null>(null);
  const record = fresh ?? saved.data?.latest ?? null;

  async function verify() {
    if (running) return;
    setRunning(true);
    setError(null);
    try {
      const body = await api<{ latest: ReproducibilityRecord }>(`/experiments/${experimentId}/reproducibility`, { method: "POST" });
      setFresh(body.latest);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Verification could not run.");
    } finally {
      setRunning(false);
    }
  }

  const c = record?.counts;
  const heading = !record ? "Not yet verified" : record.status === "verified" ? "Reproducibility verified"
    : record.status === "mismatch" ? "Reproducibility mismatch" : record.status === "incomplete" ? "Cannot verify this benchmark" : "Verification could not run";
  const failing = record?.tasks.filter(row => row.result !== "Matched") ?? [];

  return <section id="reproducibility" className="panel space-y-4" aria-labelledby="reproducibility-heading" data-status={record?.status}>
    <div className="page-heading">
      <div>
        <p className="section-label">Reproducibility</p>
        <h2 id="reproducibility-heading" className="text-xl font-semibold">{heading}</h2>
      </div>
      <button type="button" className="primary-action" onClick={verify} disabled={running} aria-busy={running}>
        {running ? "Regenerating…" : "Verify reproducibility"}
      </button>
    </div>
    <dl className="repro-facts">
      <div><dt>Seed</dt><dd className="font-mono">{seed ?? "Not recorded"}</dd></div>
      <div><dt>Generator version</dt><dd className="font-mono">{generatorVersion ?? "Not recorded"}</dd></div>
      <div><dt>Diagram sets</dt><dd>{sets ?? "Not recorded"}</dd></div>
      <div><dt>Tasks</dt><dd>{taskCount}</dd></div>
    </dl>
    {running && <p role="status">Regenerating every task from the saved seed and settings in scratch storage. Saved images and model results are not touched.</p>}
    {error && <p role="alert">{error}</p>}
    {record && c && record.status !== "incomplete" && record.status !== "error" && <div className="repro-result" role="status">
      <p><strong>Clean images</strong> — {c.imagesMatched} of {c.expectedTasks} matched</p>
      <p><strong>Task records</strong> — {c.tasksMatched} of {c.expectedTasks} matched</p>
      <p className="text-sm">Regenerated from the saved seed and settings. Saved PNGs re-hashed: {c.baselineImagesMatched} of {c.expectedTasks} match their frozen hashes.
        Proof images (separate check): {c.proofImagesMatched} of {c.expectedTasks}.
        {record.manifest && <> Checked-in manifest <code>{record.manifest.path}</code>: {record.manifest.matched ? "matches" : "does not match"}.</>}</p>
    </div>}
    {record?.status === "incomplete" && <div role="alert"><p>This benchmark predates the frozen format, so it can be browsed but not regenerated. Missing:</p>
      <ul className="list-disc pl-5">{record.missing.map(item => <li key={item}><code>{item}</code></li>)}</ul></div>}
    {record?.status === "error" && <p role="alert">{record.error}</p>}
    {failing.length > 0 && <div role="alert" className="space-y-1"><p className="font-semibold">What differed</p><ul className="list-disc pl-5">
      {failing.map((row, i) => <li key={i}>Set {row.setIndex != null ? row.setIndex + 1 : "?"} · {variantNames[row.variant ?? ""] ?? row.variant}: {row.differences.map(d =>
        `${d.label}${d.expected !== undefined ? ` (expected ${show(d.expected)}, got ${show(d.actual)})` : ""}`).join("; ")}</li>)}
    </ul></div>}
    {record && <p className="text-sm text-muted">Last checked {new Date(record.finishedAt).toLocaleString()} · Python {record.environment.python},
      Pillow {record.environment.pillow}, NetworkX {record.environment.networkx}. Full hashes are in the exported reproducibility report.</p>}
    {record && record.tasks.length > 0 && <details className="rounded-lg border border-border p-3">
      <summary>Compare all {record.tasks.length} tasks</summary>
      <div className="table-scroll mt-2"><table className="score-table">
        <thead><tr><th scope="col">Task</th><th scope="col">Variant</th><th scope="col">Result</th><th scope="col">Frozen PNG</th><th scope="col">Regenerated PNG</th><th scope="col">Proof</th></tr></thead>
        <tbody>{record.tasks.map((row, i) => <tr key={i} data-result={row.result === "Matched" ? "matched" : "differs"}>
          <th scope="row">Set {row.setIndex != null ? row.setIndex + 1 : "?"}</th>
          <td>{variantNames[row.variant ?? ""] ?? row.variant}</td>
          <td className={row.result === "Matched" ? undefined : "font-semibold text-[#B42318]"}>{row.result}</td>
          <td className="font-mono">{short(row.expectedImageSha256)}</td>
          <td className="font-mono">{short(row.regeneratedImageSha256)}</td>
          <td>{row.proofMatched ? "Matched" : "Differs"}</td>
        </tr>)}</tbody>
      </table></div>
    </details>}
  </section>;
}
