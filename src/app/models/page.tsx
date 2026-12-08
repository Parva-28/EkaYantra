"use client";
import { experimentName } from "@/lib/experimentName";
import Link from "next/link";
import { useState } from "react";
import { LAPTOP_MODELS, modelLabel } from "@/lib/modelLabels";
import { PRIMARY_BENCHMARK_ID } from "@/lib/primaryBenchmark";
import { useBackend } from "@/lib/useBackend";
import { ExperimentRecord } from "@/types/ekayantra";
import { Select } from "@/components/ui/Select";
type Provider = {provider:string;model:string;status:string;check?:{message:string;checked_at:string}};
// A missing key is the normal state of a fresh install, so it is not worded as a fault.
const statusLabel=(status:string)=>status==="Missing configuration"?"Not connected":status;
const LOCAL_PROVIDER="Local llama.cpp";
const purpose=(provider:string)=>provider==="Cloudflare"||provider==="Mock image provider"?"draws scene images for new task sets":"answers benchmark tasks";

/** Says which models a visitor can try here (API) and which ran only on the developer's laptop. */
function ModelPlaces({providers}:{providers:Provider[]}){
  const viaApi=providers.filter(p=>p.provider!==LOCAL_PROVIDER&&p.model&&p.status!=="Missing configuration");
  const laptopHere=providers.some(p=>p.provider===LOCAL_PROVIDER);
  return <section className="panel space-y-3" aria-labelledby="model-places">
    <h2 id="model-places" className="font-semibold">Where each model runs</h2>
    <div className="grid gap-4 md:grid-cols-2">
      <div className="space-y-2">
        <h3 className="text-sm font-semibold">Through APIs: try these here</h3>
        {viaApi.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{viaApi.map(p=><li key={p.provider+p.model}>
          <strong>{modelLabel(p.model)}</strong> · {p.provider} · {purpose(p.provider)}</li>)}</ul>
          : <p className="text-sm">No API key is connected on this copy, so the saved runs are what you can browse.</p>}
      </div>
      <div className="space-y-2">
        <h3 className="text-sm font-semibold">On the developer’s laptop{laptopHere?"":": not on this site"}</h3>
        <ul className="list-disc space-y-1 pl-5 text-sm">{LAPTOP_MODELS.map(id=><li key={id}><strong>{modelLabel(id)}</strong> · llama.cpp, offline</li>)}</ul>
        <p className="text-sm">{laptopHere
          ?"These run on this computer once their llama.cpp servers are started."
          :"They were downloaded and run offline on the developer’s laptop, so this hosted demo cannot reach them. Every reply, score and proof from their runs is saved and shown in "}
          {!laptopHere&&<><Link className="analytics-link" href="/method">Method</Link>.</>}</p>
      </div>
    </div>
  </section>;
}
export default function ModelsPage(){
  const options=useBackend<Provider[]>("/models");
  const sets=useBackend<ExperimentRecord[]>("/experiments");
  const [selected,setSelected]=useState("");
  const eligible=sets.data?.filter(e=>e.verificationStatus!=="needs-review")??[];
  const id=selected || (eligible.find(e=>e.id===PRIMARY_BENCHMARK_ID) ?? eligible[0])?.id;
  const connected=options.data?.some(p=>p.status==="Configured"||p.status.startsWith("Last check"))??false;
  const keyless=Boolean(options.data)&&!connected;
  return <div className="space-y-5">
    <header className="page-heading"><div><h1 className="text-3xl font-semibold">Models</h1>
    <p>Provider settings are read on the backend. A live check records the outcome of a generation or evaluation request.</p>
    </div><button className="choice" disabled={options.loading} onClick={()=>{options.retry();sets.retry();}}>Refresh status</button></header>
    {keyless&&<section className="panel space-y-2" role="status">
      <h2 className="font-semibold">No API key is needed to review this project</h2>
      <p>Saved model replies, scores and proofs are included and open without any setup. A key is only needed to send new model requests, and no keys are shipped with the code.</p>
      <div className="flex flex-wrap gap-4"><Link className="enlarge" href="/method">See the saved model scores →</Link>
      <Link className="enlarge" href={`/experiments/${PRIMARY_BENCHMARK_ID}#scores`}>Open the main benchmark’s saved runs →</Link></div>
    </section>}
    <div className="provider-grid">{options.data?.map(p=><section className="panel space-y-2" key={p.provider+p.model}>
      <h2 className="font-semibold">{p.provider}</h2><p className="break-all">{p.model ? modelLabel(p.model) : "Vision model"}</p>
      <strong className="provider-state" data-status={statusLabel(p.status)}>{statusLabel(p.status)}</strong>
      {p.check && <p className="text-sm">{new Date(p.check.checked_at).toLocaleString()} {p.check.message}</p>}
      {p.status==="Missing configuration" && <details className="text-sm"><summary className="cursor-pointer">How to connect (optional)</summary><p>Set {p.provider==="Cloudflare"?"CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN":p.provider==="NVIDIA Build"?"NVIDIA_API_KEY":"OPENROUTER_API_KEY and EKAYANTRA_VISION_MODELS"} in <code className="break-all">backend/.env.local</code>, then restart the backend.</p></details>}
    </section>)}</div>
    {options.data && <ModelPlaces providers={options.data}/>}
    {options.loading && <p role="status">Loading model status…</p>}
    {(options.error || sets.error) && <p role="alert">{options.error || sets.error}</p>}

    <section className="panel space-y-3">
      <h2 className="font-semibold">{keyless?"Browse saved task sets":"Run evaluation"}</h2>
      {eligible.length ? <><label className="form-field">Saved task set<Select aria-label="Saved task set" value={id} onChange={e=>setSelected(e.target.value)}>{eligible.map(e=><option key={e.id} value={e.id}>{experimentName(e.name)} · {e.taskCount} tasks</option>)}</Select></label>
      <Link className="primary-action inline-block" href={"/experiments/"+id}>{keyless?"Open task set and saved runs":"Open evaluation and saved runs"}</Link></> : <Link className="underline" href="/experiments/new">Create a verified task set to run an evaluation</Link>}
    </section>
  </div>;
}

