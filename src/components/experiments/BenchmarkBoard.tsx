"use client";

import Link from "next/link";
import { useState } from "react";
import { NodeGlyph, isEdgeOnPath } from "@/components/diagram/NetworkDiagram";
import type { ComparisonVariant, ExperimentRecord, NetworkDiagramSpec, VisualTask } from "@/types/ekayantra";

const variants: [ComparisonVariant, string][] = [
  ["original", "Original"],
  ["rearranged", "Rearranged"],
  ["essential-failure", "Essential failure"],
  ["backup-failure", "Backup survives"],
];

export function BenchmarkBoard({ experiment, tasks }: { experiment: ExperimentRecord; tasks: VisualTask[] }) {
  const [selected, setSelected] = useState<ComparisonVariant>("original");
  const task = tasks.find(t => t.comparison?.setIndex === 0 && t.comparison.variant === selected);
  const graph = task?.diagram as NetworkDiagramSpec | undefined;
  const path = task?.answerVerification?.networkx?.path;
  const nodes = new Map(graph?.nodes.map(n => [n.id, n]));
  return <section className="benchmark-board" aria-label="Interactive benchmark preview">
    <div className="board-copy">
      <p className="board-meta">Network diagrams</p>
      <h2>Controlled Network Benchmark</h2>
      {task && <p className="board-question">{task.question}</p>}
      <Link className="board-open" href={"/experiments/"+experiment.id}>Open benchmark <span aria-hidden>↗</span></Link>
      <small>{experiment.comparisonSetCount} sets · {experiment.taskCount} diagrams</small>
    </div>
    <div className="board-instrument">
      <div className="board-toolbar"><span>SET 01</span><span aria-live="polite">{task && "Verified reachability · "+task.referenceAnswer}</span></div>
      {graph && <svg key={selected} className="instrument-network" viewBox={`0 100 ${graph.width} ${graph.height-150}`} role="img" aria-label={`${selected} network. ${task?.explanation}`}>
        {graph.edges.map(e => {
          const a=nodes.get(e.from), b=nodes.get(e.to);
          if (!a || !b) return null;
          const failed=e.status==="failed", traced=isEdgeOnPath(e.from,e.to,path);
          return <g key={e.id}>
            <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={failed?"#ff967e":traced?"#a8efcc":"#7892a1"} strokeWidth={traced?5:3} strokeDasharray={failed?"9 8":undefined}/>
            {failed && <text x={(a.x+b.x)/2} y={(a.y+b.y)/2+7} className="broken-link">×</text>}
          </g>;
        })}
        {graph.nodes.map(n=><g key={n.id} transform={`translate(${n.x} ${n.y})`}>
          <circle r="27" fill="#172c38" stroke={path?.includes(n.id)?"#a8efcc":"#9db4c0"} strokeWidth="2"/>
          <g transform="scale(1.45)"><NodeGlyph role={n.role} stroke="#f2f6ef"/></g>
          <text y="52" textAnchor="middle" className="board-node-label">{n.label}</text>
        </g>)}
      </svg>}
      {!graph && <p className="p-6">Preview unavailable. Open the saved benchmark to inspect its diagrams.</p>}
      <div className="variant-keys" aria-label="Network variant">{variants.map(([id,label])=><button key={id} type="button" aria-pressed={id===selected} onClick={()=>setSelected(id)}>{label}</button>)}</div>
    </div>
  </section>;
}
