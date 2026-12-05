"use client";
import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/backend";
import { VisualTask } from "@/types/ekayantra";
import { WorkbookImport } from "./WorkbookImport";
import { TaskPreview } from "./TaskPreview";
import { Select } from "@/components/ui/Select";

const sample = [
  {period:"January 2026", amount:"40,000"}, {period:"February 2026", amount:"55,000"}, {period:"March 2026", amount:"50,000"}
];
export function SalesForm() {
  const router = useRouter();
  const [rows, setRows] = useState(sample);
  const [title, setTitle] = useState("");
  const [unit, setUnit] = useState("INR");
  const [questionType, setType] = useState("highest-sales");
  const [paste, setPaste] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const lock = useRef(false);
  const [draft, setDraft] = useState<{body:string;task:VisualTask;key:string}>();
  const body = JSON.stringify({rows, title, unit, questionType});
  const current = draft?.body === body ? draft : undefined;

  async function submit(save: boolean) {
    if (lock.current || (save && !current)) return;
    lock.current = true;
    setError(""); setBusy(true);
    try {
      if (save && current) {
        const saved = await api<{id:string}>("/charts/save",{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":current.key},body});
        router.push("/experiments/" + saved.id);
      } else {
        const task = await api<VisualTask>("/charts/preview",{method:"POST",headers:{"Content-Type":"application/json"},body});
        setDraft({body,task,key:crypto.randomUUID()});
      }
    } catch (e) {
      const message = e instanceof Error ? e.message : "Could not process the chart.";
      setError(message);
      const row = /Row (\d+):/i.exec(message)?.[1];
      if (row) {
        const field = message.includes("amount") ? "Gross sales" : "Period";
        requestAnimationFrame(()=>form.current?.querySelector<HTMLInputElement>(`[aria-label="${field} ${row}"]`)?.focus());
      }
    }
    finally {lock.current=false;setBusy(false);}
  }
  function applyPaste() {
    const pairs = paste.trim().split(/\r?\n/).map(line => line.split("\t"));
    if (pairs[0]?.[0].trim().toLowerCase() === "period") pairs.shift();
    if (pairs.length < 2 || pairs.length > 12 || pairs.some(p => p.length !== 2 || p.some(cell=> !cell.trim()))) {
      form.current?.querySelector("textarea")?.focus(); setError("Paste 2–12 rows with a tab between each period and amount."); return;
    }
    setRows(pairs.map(([period,amount])=>({period:period.trim(),amount:amount.trim()}))); setError(""); setPaste("");
  }
  return <div className="generator-grid">
    <form ref={form} className="panel" onSubmit={e=>{e.preventDefault();void submit(false);}}>
      <fieldset disabled={busy} className="space-y-4"><WorkbookImport onApply={setRows}/>
        <label className="form-field">Chart title (optional)<input maxLength={60} value={title} onChange={e=>setTitle(e.target.value)} placeholder="Gross sales"/></label>
        <label className="form-field">Currency or unit<input required maxLength={16} value={unit} onChange={e=>setUnit(e.target.value)}/></label>
        <table className="sales-table w-full text-left text-sm"><thead><tr><th>Period</th><th>Gross sales</th><th><span className="sr-only">Remove</span></th></tr></thead>
        <tbody>{rows.map((row,i)=><tr key={i}>{(["period","amount"] as const).map(field=><td key={field} className="pr-1 py-1">
          <input className="data-cell" required aria-label={(field==="period"?"Period":"Gross sales")+" "+(i+1)} value={row[field]} onChange={e=>setRows(rows.map((r,j)=>j===i?{...r,[field]:e.target.value}:r))}/>
        </td>)}<td><button type="button" className="choice" aria-label={"Remove row "+(i+1)} onClick={()=>setRows(rows.filter((_,j)=>j!==i))}>×</button></td></tr>)}</tbody></table>
        <div className="flex flex-wrap gap-2"><button type="button" className="choice" disabled={rows.length>=12} onClick={()=>setRows([...rows,{period:"",amount:""}])}>Add row</button>
        <button type="button" className="choice" onClick={()=>{setRows(sample);setUnit("INR");setError("");}}>Load sample</button></div>
        <details><summary>Paste spreadsheet rows</summary><label className="form-field">Two columns, separated by tabs<textarea value={paste} onChange={e=>setPaste(e.target.value)} /></label>
        <button type="button" className="choice" onClick={applyPaste}>Apply rows</button></details>
        <label className="form-field">Question type<Select aria-label="Question type" value={questionType} onChange={e=>setType(e.target.value)}><option value="highest-sales">Highest sales</option><option value="lowest-sales">Lowest sales</option><option value="largest-increase">Largest increase</option></Select></label>
        {error && <p role="alert" className="text-red-800">{error}</p>}
        <div className="flex flex-wrap gap-2"><button className={current ? "choice" : "primary-action"} type="submit">Preview chart</button><button className={current ? "primary-action" : "choice"} type="button" disabled={!current} onClick={()=>void submit(true)}>Save task</button></div>
      </fieldset>
      {busy && <p role="status">Processing chart…</p>}
    </form>
    <TaskPreview key={current?.key || "empty"} task={current?.task}>{!current && <p>Preview the entered values to inspect the clean chart, question and calculation.</p>}</TaskPreview>
  </div>;
}

