"use client";
import { experimentName } from "@/lib/experimentName";
import Link from "next/link";
import { useState } from "react";
import { modelLabel } from "@/lib/modelLabels";
import { useBackend } from "@/lib/useBackend";
import { ExperimentRecord } from "@/types/ekayantra";
type Provider = {provider:string;model:string;status:string;check?:{message:string;checked_at:string}};
export default function ModelsPage(){
  const options=useBackend<Provider[]>("/models");
  const sets=useBackend<ExperimentRecord[]>("/experiments");
  const [selected,setSelected]=useState("");
  const eligible=sets.data?.filter(e=>e.verificationStatus!=="needs-review")??[];
  const id=selected || eligible[0]?.id;
  return <div className="space-y-5">
    <header className="page-heading"><div><h1 className="text-3xl font-semibold">Models</h1>
    <p>Provider settings are read on the backend. A live check records the outcome of a generation or evaluation request.</p>
    </div><button className="choice" disabled={options.loading} onClick={()=>{options.retry();sets.retry();}}>Refresh status</button></header>
    <div className="provider-grid">{options.data?.map(p=><section className="panel space-y-2" key={p.provider+p.model}>
      <h2 className="font-semibold">{p.provider}</h2><p className="break-all">{p.model ? modelLabel(p.model) : "Vision model"}</p>
      <strong className="provider-state" data-status={p.status}>{p.status}</strong>
      {p.check && <p className="text-sm">{new Date(p.check.checked_at).toLocaleString()} {p.check.message}</p>}
      {p.status==="Missing configuration" && <p className="text-sm">Set {p.provider==="Cloudflare"?"CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN":p.provider==="NVIDIA Build"?"NVIDIA_API_KEY":"OPENROUTER_API_KEY and EKAYANTRA_VISION_MODELS"} in backend/.env.local.</p>}
    </section>)}</div>
    {options.loading && <p role="status">Loading model status…</p>}
    {(options.error || sets.error) && <p role="alert">{options.error || sets.error}</p>}

    <section className="panel space-y-3">
      <h2 className="font-semibold">Run evaluation</h2>
      {eligible.length ? <><label className="form-field">Saved task set<select value={id} onChange={e=>setSelected(e.target.value)}>{eligible.map(e=><option key={e.id} value={e.id}>{experimentName(e.name)} · {e.taskCount} tasks</option>)}</select></label>
      <Link className="primary-action inline-block" href={"/experiments/"+id}>Open evaluation and saved runs</Link></> : <Link className="underline" href="/experiments/new">Create a verified task set to run an evaluation</Link>}
    </section>
  </div>;
}

