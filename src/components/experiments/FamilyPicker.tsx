"use client";
import { useId, useRef, useState } from "react";
import { IMAGE_FAMILIES } from "@/data/fixtures";
import { useBackend } from "@/lib/useBackend";
import { ImageFamilyId, VisualTask } from "@/types/ekayantra";

export function FamilyPicker({value,onChange,disabled}:{value:ImageFamilyId;onChange:(v:ImageFamilyId)=>void;disabled:boolean}) {
  const examples = useBackend<VisualTask[]>("/tasks");
  const [open,setOpen]=useState(false);
  const [search,setSearch]=useState("");
  const collectionId = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const current=IMAGE_FAMILIES.find(f=>f.id===value)!;
  const filtered = IMAGE_FAMILIES.filter(f => f.available &&
    `${f.label} ${f.description}`.toLowerCase().includes(search.trim().toLowerCase()));
  function closeCollection() {
    setOpen(false);
    setSearch("");
    trigger.current?.focus();
  }
  return <section className="family-studio" onKeyDown={event => {
    if (open && event.key === "Escape") { event.preventDefault(); closeCollection(); }
  }}>
    <div className="studio-heading"><div><p className="section-label">Image family</p><h2>{current.label}</h2><p>{current.description}</p></div>
      <button ref={trigger} type="button" className="secondary-action" disabled={disabled} aria-expanded={open} aria-controls={collectionId}
        onClick={() => open ? closeCollection() : setOpen(true)}>{open?"Close collection":"Browse families"} <span aria-hidden="true">{open ? "−" : "+"}</span></button></div>
    <div id={collectionId} hidden={!open}>{open && <div className="family-collection"><label className="form-field">Find an image family<input autoFocus value={search} onChange={e=>setSearch(e.target.value)} placeholder="Try maps, charts, ECG…"/></label>
      <div className="family-tiles">{filtered.map((f,i)=>{const image=examples.data?.find(t=>t.family===f.id && t.questionType!=="described-scene")?.questionImage;return <button className="family-tile" key={f.id} type="button" aria-pressed={f.id===value} onClick={()=>{onChange(f.id);closeCollection();}}>
        {image ? <span className="family-thumb">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={image} alt="" loading="lazy"/></span> : <span className="family-art" style={{"--tile-hue":String((i*43)%360)} as React.CSSProperties} aria-hidden><span/><span/><span/></span>}<strong>{f.label}</strong><small>{f.description}</small>
      </button>;})}</div>
      {!filtered.length && <p>No matching families. <button type="button" className="choice" onClick={()=>setSearch("")}>Clear search</button></p>}
    </div>}</div>
  </section>;
}
