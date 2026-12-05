"use client";
import { useState } from "react";
import { api } from "@/lib/backend";
import { Select } from "@/components/ui/Select";
type Sheet={name:string;rows:string[][]};
export function WorkbookImport({onApply}:{onApply:(rows:{period:string;amount:string}[])=>void}) {
  const [sheets,setSheets]=useState<Sheet[]>([]);
  const [sheet,setSheet]=useState(0),[period,setPeriod]=useState(0),[amount,setAmount]=useState(1);
  const [busy,setBusy]=useState(false),[error,setError]=useState("");
  const data=sheets[sheet];
  return <section className="import-zone space-y-3"><h2>Bring your spreadsheet</h2><p>Upload Excel, choose your columns, then review the chart data.</p>
    <input type="file" accept=".xlsx" aria-label="Upload Excel workbook" disabled={busy} onChange={async e=>{
      const file=e.target.files?.[0];if(!file)return;setError("");setSheets([]);
      if(file.size>4_000_000){setError("Choose a workbook under 4 MB.");return;}
      setBusy(true);
      try{const content=await new Promise<string>((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(String(r.result).split(",")[1]);r.onerror=()=>reject(Error("Could not read the file."));r.readAsDataURL(file);});
      const result=await api<{sheets:Sheet[]}>("/charts/workbook",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({content})});setSheets(result.sheets);setSheet(0);setPeriod(0);setAmount(1);}
      catch(e){setError(e instanceof Error?e.message:"Import failed.");}finally{setBusy(false);}
    }}/>
    {busy&&<p role="status">Reading workbook…</p>}
    {data&&<><label className="form-field">Worksheet<Select aria-label="Worksheet" value={sheet} onChange={e=>{setSheet(+e.target.value);setPeriod(0);setAmount(1);}}>{sheets.map((s,i)=><option key={i} value={i}>{s.name}</option>)}</Select></label>
    <div className="import-columns">{[["Period column",period,setPeriod],["Amount column",amount,setAmount]].map(([label,value,set])=><label className="form-field" key={String(label)}>{String(label)}<Select aria-label={String(label)} value={value as number} onChange={e=>(set as (v:number)=>void)(+e.target.value)}>{data.rows[0].map((h,i)=><option value={i} key={i}>{h||`Column ${i+1}`}</option>)}</Select></label>)}</div>
    <p className="text-sm">{data.rows.length-1} rows found. Charts support 2–12 monthly observations.</p>
    <button type="button" className="choice" onClick={()=>{if(period===amount){setError("Choose two different columns.");return;}const rows=data.rows.slice(1).filter(r=>r[period]||r[amount]);if(rows.length<2||rows.length>12){setError("Choose a sheet with 2–12 data rows.");return;}onApply(rows.map(r=>({period:r[period]??"",amount:r[amount]??""})));setError("");}}>Apply columns to table</button></>}
    {error&&<p role="alert">{error}</p>}
  </section>;
}
