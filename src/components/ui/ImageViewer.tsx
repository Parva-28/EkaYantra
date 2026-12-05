"use client";
import { useRef, useState } from "react";

export function ImageViewer({src, label}: {src: string; label: string}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [zoom, setZoom] = useState(false);
  return <>
    <button type="button" className="enlarge" onClick={()=>dialog.current?.showModal()} aria-label={`Enlarge ${label}`}>Enlarge ↗</button>
    <dialog onClose={()=>setZoom(false)} ref={dialog} className="image-dialog" aria-label={label} onClick={event=>{if(event.target===dialog.current)dialog.current.close();}}>
      <header><strong>{label}</strong><div className="flex gap-2"><button className="choice" type="button" aria-pressed={zoom} onClick={()=>setZoom(!zoom)}>{zoom ? "Fit image" : "Actual size"}</button><button className="choice" type="button" onClick={()=>dialog.current?.close()}>Close</button></div></header>
      <div className={zoom ? "image-scroll zoomed" : "image-scroll"}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={src} alt={label}/></div>
      <a className="enlarge" href={src} target="_blank" rel="noreferrer">Open original PNG ↗</a>
    </dialog>
  </>;
}
