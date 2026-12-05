"use client";
import { PointerEvent, useRef, useState } from "react";
import { SceneOval, VisualTask } from "@/types/ekayantra";
import { TaskImage } from "@/components/tasks/TaskImage";

type Point = {x:number;y:number};
function position(e: PointerEvent<HTMLDivElement>): Point {
  const box=e.currentTarget.getBoundingClientRect();
  const clamp=(v:number)=>Math.min(1,Math.max(0,v));
  return {x:clamp((e.clientX-box.left)/box.width),y:clamp((e.clientY-box.top)/box.height)};
}
function bounds(a:Point,b:Point): SceneOval {
  return {left:Math.min(a.x,b.x),top:Math.min(a.y,b.y),right:Math.max(a.x,b.x),bottom:Math.max(a.y,b.y)};
}

export function SceneProof({task,oval,onMark,proof,setProof}:{task:VisualTask;oval?:SceneOval;onMark:(o:SceneOval)=>void;proof:boolean;setProof:(v:boolean)=>void}) {
  const [drag,setDrag]=useState<SceneOval>();
  const anchor=useRef<Point|null>(null);
  const reviewed=task.verificationStatus==="human-verified";
  const shown=drag??oval;
  return <section className="panel space-y-3">
    <div className="flex flex-wrap gap-2"><button className="choice" aria-pressed={!proof} onClick={()=>setProof(false)}>Clean input</button>
      <button className="choice" aria-pressed={proof} onClick={()=>setProof(true)}>Verification proof</button></div>
    {!proof || reviewed ? <TaskImage task={task} explanation={proof}/> :
    <>
      <p>Drag on the image to draw an oval around the object, then confirm the answer.</p>
      <div className="relative touch-none select-none cursor-crosshair" aria-label="Draw an oval on the image"
        onPointerDown={e=>{if (!e.isPrimary || e.button!==0) return; e.currentTarget.setPointerCapture(e.pointerId);anchor.current=position(e);setDrag(bounds(anchor.current,anchor.current));}}
        onPointerMove={e=>{if(anchor.current && e.isPrimary)setDrag(bounds(anchor.current,position(e)));}}
        onPointerUp={e=>{if(!anchor.current || !e.isPrimary)return;const box=bounds(anchor.current,position(e));anchor.current=null;setDrag(undefined);if(box.right-box.left>=.01 && box.bottom-box.top>=.01)onMark(box);}}
        onPointerCancel={()=>{anchor.current=null;setDrag(undefined);}}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={task.questionImage} alt="Saved scene to mark for verification" draggable={false} className="block w-full"/>
        {shown && <span aria-hidden="true" style={{position:"absolute",border:"3px solid #16824a",borderRadius:"50%",pointerEvents:"none",left:shown.left*100+"%",top:shown.top*100+"%",width:(shown.right-shown.left)*100+"%",height:(shown.bottom-shown.top)*100+"%"}}/>}
      </div>
      <details><summary>Enter oval bounds with the keyboard</summary>
        <form className="grid grid-cols-2 gap-2 py-2" onSubmit={e=>{e.preventDefault();const d=new FormData(e.currentTarget);
          const v={left:Number(d.get("left"))/100,right:Number(d.get("right"))/100,top:Number(d.get("top"))/100,bottom:Number(d.get("bottom"))/100};
          if(v.right>v.left && v.bottom>v.top)onMark(v);else (e.currentTarget.elements.namedItem("right") as HTMLInputElement).setCustomValidity("Right and bottom must exceed left and top.");e.currentTarget.reportValidity();}}>
          {(["left","top","right","bottom"] as const).map(k=><label key={k} className="form-field capitalize">{k} (%)<input required name={k} type="number" min={0} max={100} step={1} onChange={e=>{const r=e.target.form?.elements.namedItem("right") as HTMLInputElement;r?.setCustomValidity("");}}/></label>)}
          <button className="choice">Apply oval</button>
        </form>
      </details>
    </>}
    {proof && reviewed && <p>{task.explanation || "This earlier review has no saved oval. Edit the review to mark the object."}</p>}
  </section>;
}

