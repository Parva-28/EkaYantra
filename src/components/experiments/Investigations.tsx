"use client";
import Link from "next/link";
import {useParams,useSearchParams} from "next/navigation";
import {useEffect,useRef,useState} from "react";
import {api,ExperimentDetail} from "@/lib/backend";
import {useBackend} from "@/lib/useBackend";
import {EvaluationOptions,VisualTask} from "@/types/ekayantra";
import {HostedRunNote} from "./HostedRunNote";
import {modelLabel} from "@/lib/modelLabels";
import {PRIMARY_BENCHMARK_ID} from "@/lib/primaryBenchmark";
import {TaskImage} from "@/components/tasks/TaskImage";
import { Select } from "@/components/ui/Select";
type Attempt={taskId:string;condition:string;prompt:string;task:VisualTask;result?:{status:string;rawResponse?:string;error?:string;verdict?:string;routeStatus?:string;explanation?:string;reusedFrom?:string}};
type Run={id:string;kind:string;scope?:"failed-links";model:string;provider:string;status:string;requests:number;reused:number;items:Attempt[]};
const source=(r:Run)=>r.provider.toLowerCase().includes("mock")?"Fixture responses":r.model.startsWith("local/")?"Real · local model":"Real · hosted model";
const transition=(hidden?:Attempt["result"],visible?:Attempt["result"])=>{
 if(!hidden||!visible)return "No reply saved.";
 if(hidden.status==="abstained"&&visible.status==="correct")return "Abstained with image hidden, correct with image visible";
 if(hidden.status==="incorrect"&&visible.status==="correct")return "Wrong with image hidden, correct with image visible";
 if(hidden.status==="correct"&&visible.status==="incorrect")return "Correct with image hidden, wrong with image visible";
 return `Hidden ${hidden.status} · visible ${visible.status}`;
};
// Grow the same-origin challenge frame with its content so the page has one scrollbar.
// An effect is used because the frame can finish loading before React attaches handlers.
function ChallengeFrame({ src }: { src: string }) {
  const ref = useRef<HTMLIFrameElement>(null);
  useEffect(() => {
    const frame = ref.current;
    if (!frame) return;
    let observer: ResizeObserver | undefined;
    const fit = () => {
      const body = frame.contentDocument?.body;
      if (!body?.childElementCount) return;
      observer?.disconnect();
      observer = new ResizeObserver(() => { frame.style.height = `${body.scrollHeight + 2}px`; });
      observer.observe(body);
    };
    frame.addEventListener("load", fit);
    fit();
    return () => { frame.removeEventListener("load", fit); observer?.disconnect(); };
  }, [src]);
  return <iframe ref={ref} title="Judge’s Challenge" className="challenge-frame" src={src} />;
}

export function Investigations(){
 const {id}=useParams<{id:string}>();
 const search=useSearchParams();
 const view=search.get("view");
 const [kind,setKind]=useState<"blind"|"route"|"challenge">(view==="challenge"?"challenge":view==="route"?"route":"blind");
 const [model,setModel]=useState(""),[plan,setPlan]=useState<Run>(),[error,setError]=useState(""),[busy,setBusy]=useState(false),[selected,setSelected]=useState(search.get("task")??""),[proof,setProof]=useState(false);
 const lock=useRef(false),key=useRef(crypto.randomUUID());
 const detail=useBackend<ExperimentDetail>(`/experiments/${id}`);
 const options=useBackend<EvaluationOptions>("/evaluation/options");
 const history=useBackend<Run[]>(`/experiments/${id}/investigations`);
 const controlled=detail.data?.experiment.mode==="controlled-network-benchmark";
 const [allRouteTasks,setAllRouteTasks]=useState(false);
 const requestScope=kind==="route"&&controlled&&!allRouteTasks ? "failed-links" : undefined;
 const models=options.data?.models.filter(id=>id!==options.data?.nvidiaModel)??[];
 const chosen=models.includes(model)?model:models[0];
 const [runId,setRunId]=useState(search.get("run")??"");
 const run=history.data?.find(r=>r.id===runId&&r.kind===kind)??history.data?.find(r=>r.kind===kind);
 const active=history.data?.some(r=>r.status==="running");
 // Re-arm after every response: `active` stays true while a run is going, so it alone would poll only once.
 useEffect(()=>{if(!active)return;const timer=setTimeout(history.refresh,1500);return()=>clearTimeout(timer)},[active,history.data,history.refresh]);
 const ids=[...new Set(run?.items.map(i=>i.taskId))];
 const taskId=ids.includes(selected)?selected:ids[0];
 const rows=run?.items.filter(i=>i.taskId===taskId)??[];
 const tasks=detail.data?.tasks??[];
 const task=tasks.find(t=>t.id===taskId);
 const comparable=ids.map(t=>run!.items.filter(i=>i.taskId===t)).filter(pair=>pair.length===2&&pair.every(i=>["correct","incorrect"].includes(i.result?.status??"")));
 const hiddenCorrect=comparable.filter(p=>p.some(i=>i.condition==="hidden"&&i.result?.status==="correct")).length;
 const visibleCorrect=comparable.filter(p=>p.some(i=>i.condition==="visible"&&i.result?.status==="correct")).length;
 async function action(path:string,body?:object){if(lock.current)return;lock.current=true;setBusy(true);setError("");try{
 const r=await api<Run>(`/experiments/${id}/investigations${path}`,{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":key.current},body:JSON.stringify(body??{})});
 if(path==="/plan")setPlan(r);else{setRunId(r.id);setPlan(undefined);key.current=crypto.randomUUID();history.retry()}
 }catch(e){setError(e instanceof Error?e.message:"Request failed")}finally{lock.current=false;setBusy(false)}}
 return <div className="space-y-6"><Link href={`/experiments/${id}`} className="enlarge">← Back to benchmark</Link><h1>Investigate the evidence</h1>
 <div className="source-studio">{[["blind","Blind vs. Sighted"],["challenge","Judge’s Challenge"],["route","Show Me the Route"]].map(([value,label])=><button type="button" className="source-card" aria-pressed={kind===value} key={value} onClick={()=>{setKind(value as typeof kind);setPlan(undefined);setError("");setProof(false)}}>{label}</button>)}</div>
 {kind==="challenge"?<ChallengeFrame src={`/api/experiments/${id}/challenge`}/>:<>
 <section className="panel space-y-4"><h2>{kind==="blind"?"Test with the image hidden":"Check the model’s route"}</h2>
 <p>{kind==="blind"?"This comparison requires four frozen sets with eight failure diagrams, four Yes and four No. Always answering Yes scores 4/8 on that balanced set.":"Ask for a verdict and an ordered route. Each hop is checked against the saved graph."}</p>
 {chosen?<label className="form-field">Model<Select aria-label="Model" value={chosen} disabled={busy||active} onChange={e=>{setModel(e.target.value);setPlan(undefined)}}>{models.map(m=><option key={m} value={m}>{modelLabel(m)}</option>)}</Select></label>
 :options.data?<div role="status" className="space-y-2"><p><strong>Reviewing needs no API key. Only sending new requests does.</strong></p>
 {history.data&&(history.data.some(r=>r.kind===kind)?<p>Saved investigations are shown below.</p>
 :id!==PRIMARY_BENCHMARK_ID?<p><Link className="primary-action inline-block" href={`/experiments/${PRIMARY_BENCHMARK_ID}/investigate?view=${kind}`}>Open the saved results on the main benchmark</Link></p>
 :<p>No saved run for this screen. The Judge’s Challenge works without a model.</p>)}
 <Link className="enlarge" href="/models">Connect your own model (optional) →</Link></div>
 :!options.error&&<p role="status">Checking for connected models…</p>}
 {chosen&&<>{kind==="route"&&controlled&&<label className="form-field">Diagrams<Select aria-label="Diagrams" value={allRouteTasks?"all":"failures"} disabled={busy||active} onChange={e=>{setAllRouteTasks(e.target.value==="all");setPlan(undefined)}}><option value="failures">Failed-link diagrams</option><option value="all">All diagrams</option></Select></label>}
 {options.data?.hostedDemo&&<HostedRunNote/>}
 <button className="choice" disabled={busy||active} onClick={()=>void action("/plan",{kind,model:chosen,scope:requestScope})}>Review request plan</button></>}
 {plan&&<div><p>{plan.items.length} scheduled inputs · {plan.reused} matching visible replies reused · <strong>{plan.requests} new requests</strong> · {plan.model}</p><p>{kind==="blind"?"Both conditions use the same question, model and settings. Requests run in a reproducible mixed order.":"The model gives a reachability verdict and an ordered route. Each hop is checked against the graph."}</p><button className="primary-action" disabled={busy||active} onClick={()=>void action("",{kind,model:chosen,scope:requestScope})}>Run {plan.requests} requests</button></div>}
 {error&&<p role="alert">{error}</p>}{options.error&&<p role="alert">{options.error}</p>}
 </section>
 {history.error&&<p role="alert">{history.error}</p>}
 {run&&<><label className="form-field">Saved investigations<Select aria-label="Saved investigations" value={run.id} onChange={e=>setRunId(e.target.value)}>{history.data?.filter(r=>r.kind===kind).map((r,i)=><option key={r.id} value={r.id}>{modelLabel(r.model)} · {r.status} · run {i+1}</option>)}</Select></label>
 <p>{source(run)} · {run.status} · {run.items.filter(i=>i.result).length}/{run.items.length} completed</p>
 {["partial","interrupted"].includes(run.status)&&<button className="choice" disabled={busy||active} onClick={()=>void action(`/${run.id}/resume`)}>Resume unattempted requests</button>}
 {kind==="blind"?<>
 <div className="review-images">{["hidden","visible"].map(condition=>{const items=run.items.filter(i=>i.condition===condition);const count=(status:string)=>items.filter(i=>i.result?.status===status).length;return <div className="panel space-y-2" key={condition}><h2>{condition==="hidden"?"Image hidden":"Image visible"}</h2><p>{items.length} scheduled · {items.filter(i=>i.result).length} completed · {count("correct")+count("incorrect")} scorable</p><p>{count("correct")} correct · {count("incorrect")} incorrect · {count("abstained")} abstained · {count("unscorable")} unscorable · {count("error")} request failed</p></div>})}</div>
 <p>{comparable.length?`Accuracy change on ${comparable.length} comparable pairs: ${((visibleCorrect-hiddenCorrect)*100/comparable.length).toFixed(1)} percentage points.`:"No comparable pairs."} These observations apply to these diagrams.</p>
 <p>Abstention to correct · {ids.filter(t=>{const pair=run.items.filter(i=>i.taskId===t);return pair.some(i=>i.condition==="hidden"&&i.result?.status==="abstained")&&pair.some(i=>i.condition==="visible"&&i.result?.status==="correct")}).length}</p>
 <div className="table-scroll"><table className="score-table"><thead><tr>{["Diagram","Verified answer","Hidden reply","Visible reply","What changed"].map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>{ids.map((t,i)=>{const pair=run.items.filter(i=>i.taskId===t),h=pair.find(i=>i.condition==="hidden")?.result,v=pair.find(i=>i.condition==="visible")?.result;return <tr key={t}><td><button className="enlarge" onClick={()=>{setSelected(t);setProof(false)}}>Diagram {i+1}</button></td><td>{proof?pair[0].task.referenceAnswer:"Reveal proof to inspect"}</td><td>{h?.rawResponse||h?.error||"No reply saved."}</td><td>{v?.rawResponse||v?.error||"No reply saved."}</td><td>{transition(h,v)}</td></tr>})}</tbody></table></div>
 </>:<p>Valid routes · {run.items.filter(i=>i.result?.status==="correct"&&i.result?.verdict==="Yes"&&i.result?.routeStatus==="valid").length} / {run.items.filter(i=>i.result?.status==="correct"&&i.result?.verdict==="Yes").length} correctly answered Yes cases. Missing routes · {run.items.filter(i=>i.result?.status==="correct"&&i.result?.verdict==="Yes"&&i.result?.routeStatus==="missing").length}</p>}
 <label className="form-field">Inspect diagram<Select aria-label="Inspect diagram" value={taskId} onChange={e=>{setSelected(e.target.value);setProof(false)}}>{ids.map((t,i)=><option value={t} key={t}>Diagram {i+1}</option>)}</Select></label>
 <div className="review-images">{rows.map(item=>{const index=run.items.indexOf(item),src=`/api/experiments/${id}/investigations/${run.id}/inputs/${index}`;return <section className="panel space-y-3" key={item.condition}><h2>{item.condition==="hidden"?"Image hidden":"Clean input"}</h2><InputImage src={src}/><p>{item.prompt}</p><strong>{item.result ? `Verdict ${item.result.status}` : "No reply saved."}{item.result?.routeStatus&&` · route ${item.result.routeStatus}`}</strong><pre className="review-raw">{item.result?.rawResponse||item.result?.error||"No reply saved."}</pre>{item.result?.explanation&&<p>{item.result.explanation}</p>}{kind==="route"&&item.result&&<details><summary>Model’s route</summary><InputImage src={src+"?overlay=true"}/><p>Green lines show checked hops. A magenta line and red cross mark the first invalid hop proposed by the model.</p></details>}</section>})}</div>
 {task&&<section className="panel space-y-3"><button className="choice" aria-expanded={proof} onClick={()=>setProof(!proof)}>Reveal proof</button>{proof&&<><p>Verified answer · {task.referenceAnswer}</p><TaskImage task={task} explanation/><p>{task.explanation}</p></>}</section>}
 </>}
 </>}
 </div>
}
function InputImage({src}:{src:string}){return <a href={src} target="_blank" rel="noreferrer" aria-label="Enlarge input image">
 {/* eslint-disable-next-line @next/next/no-img-element */}
 <img src={src} alt="Evaluation input" className="w-full rounded-lg border"/>
 </a>}
