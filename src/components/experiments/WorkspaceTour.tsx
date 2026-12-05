"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";


const steps = [
  { id: "benchmark", title: "Start with a network", text: "The benchmark compares four versions of one network. Follow the links from Computer A to Server B and decide whether a route survives." },
  { id: "proof", title: "Check the evidence", text: "A saved diagram has two views. Clean input is what the model sees. Reveal proof shows the independently verified route or the devices that remain reachable." },
  { id: "create", title: "Make your own test", text: "Open Create experiment, choose an image family and generate tasks. You can also bring your own sales data or reviewed images." },
  { id: "library", title: "Inspect a saved task", text: "Use the Task library to find an image, read its question and check the reference answer." },
  { id: "method", title: "Compare model answers", text: "Open Method to see how the models performed on identical images. Check how many replies were graded, then inspect an example." },
] as const;

const preference = "ekayantra.workspace-tour.v1";

export function WorkspaceTour() {
  const [seen, setSeen] = useState(false);
  const [index, setIndex] = useState<number | null>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const halo = useRef<HTMLDivElement>(null);
  const card = useRef<HTMLDivElement>(null);
  const position = useRef(0);
  const step = index === null ? null : steps[index];

  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      try { setSeen(localStorage.getItem(preference) === "seen"); } catch { /* Storage is optional. */ }
    });
    return () => cancelAnimationFrame(frame);
  }, []);

  function remember() {
    setSeen(true);
    try { localStorage.setItem(preference, "seen"); } catch { /* The tour also works in memory. */ }
  }

  function close() {
    dialog.current?.close();
    setIndex(null);
    remember();
    launcher.current?.focus({ preventScroll: true });
    window.scrollTo({ top: position.current, behavior: "instant" });
  }

  useLayoutEffect(() => {
    const modal = dialog.current;
    const panel = card.current;
    const ring = halo.current;
    if (!step || !modal || !panel || !ring) return;
    if (!modal.open) modal.showModal();
    const target = document.querySelector<HTMLElement>(`[data-tour="${step.id}"]`);
    if (!target) return;
    target.scrollIntoView({ block: "center", behavior: "instant" });
    let frame = 0;
    let lastBounds = "";
    function align() {
      if (!target || !panel || !ring || !modal) return;
      const box = target.getBoundingClientRect();
      const width = modal.clientWidth, height = modal.clientHeight;
      frame = requestAnimationFrame(align);
      // Animated and asynchronously loaded content can move a control without resizing it.
      const bounds = [box.x, box.y, box.width, box.height, width, height, panel.offsetWidth, panel.offsetHeight].join(",");
      if (bounds === lastBounds) return;
      lastBounds = bounds;
      Object.assign(ring.style, { left: box.left - 4 + "px", top: box.top - 4 + "px",
        width: box.width + 8 + "px", height: box.height + 8 + "px" });
      const below = box.bottom + 16;
      const top = below + panel.offsetHeight <= height - 12 ? below : box.top - panel.offsetHeight - 16;
      panel.style.top = Math.max(12, Math.min(top, height - panel.offsetHeight - 12)) + "px";
      panel.style.left = Math.max(12, Math.min(box.left, width - panel.offsetWidth - 12)) + "px";
    }
    align();
    return () => cancelAnimationFrame(frame);
  }, [step]);

  return <>
    <aside className={seen ? "workspace-tour-replay" : "workspace-tour-welcome"} aria-label="Workspace guide">
      {!seen && <div><strong>New to EkaYantra?</strong><p>Follow one diagram from question to verified answer.</p></div>}
      <button ref={launcher} type="button" className="workspace-tour-start" onClick={() => {
        position.current = window.scrollY;
        setIndex(0);
      }}><span aria-hidden="true">â—Ž</span> {seen ? "Workspace tour" : "Take a quick tour"}</button>
      {!seen && <button type="button" className="workspace-tour-dismiss" onClick={() => {
        remember(); launcher.current?.focus();
      }} aria-label="Dismiss tour invitation">Ã—</button>}
    </aside>
    <dialog ref={dialog} className="workspace-tour-dialog" aria-labelledby="tour-title" aria-describedby="tour-description"
      onCancel={event => { event.preventDefault(); close(); }}>
      {step && index !== null && <>
        <div aria-hidden="true" ref={halo} className="workspace-tour-halo" />
        <div ref={card} className="workspace-tour-card">
          <div aria-live="polite" aria-atomic="true">
            <small>Workspace tour Â· {index + 1} of {steps.length}</small>
            <h2 id="tour-title">{step.title}</h2><p id="tour-description">{step.text}</p>
          </div>
          <div className="workspace-tour-actions">
            <button type="button" onClick={close}>Skip tour</button>
            {index > 0 && <button type="button" onClick={() => setIndex(index - 1)}>Back</button>}
            <button type="button" className="workspace-tour-next" onClick={() => index === steps.length - 1 ? close() : setIndex(index + 1)}>
              {index === steps.length - 1 ? "Finish" : "Next"}
            </button>
          </div>
        </div>
      </>}
    </dialog>
  </>;
}
