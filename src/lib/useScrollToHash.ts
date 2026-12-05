import { useEffect } from "react";

const SETTLE_MS = 5000;

// Sections such as #scores appear only after saved data loads, so the browser's own jump misses them.
// Keep the target in view while the page above it settles, and stop as soon as the reader takes over.
export function useScrollToHash(ready: boolean): void {
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (!ready || !id) return;
    const jump = () => document.getElementById(id)?.scrollIntoView({ block: "start", behavior: "instant" });
    const observer = new ResizeObserver(jump);
    const inputs = ["wheel", "touchstart", "keydown", "pointerdown"] as const;
    const stop = () => {
      observer.disconnect();
      inputs.forEach(name => window.removeEventListener(name, stop));
    };
    inputs.forEach(name => window.addEventListener(name, stop, { passive: true }));
    observer.observe(document.body);
    const timer = window.setTimeout(stop, SETTLE_MS);
    return () => { window.clearTimeout(timer); stop(); };
  }, [ready]);
}
