"use client";

export function ThemeToggle() {
  function toggle() {
    const root = document.documentElement;
    const theme = root.dataset.theme === "dark" ? "light" : "dark";
    const apply = () => { root.dataset.theme = theme; };
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // Crossfade the two themes where the browser can.
    if (still || !document.startViewTransition) apply();
    else document.startViewTransition(apply);
    try { localStorage.setItem("ekayantra-theme", theme); } catch { /* Private browsing */ }
  }

  return <button className="theme-switch" type="button" onClick={toggle}>
    <span className="to-dark"><span aria-hidden="true">☾</span> Dark mode</span>
    <span className="to-light"><span aria-hidden="true">☀</span> Light mode</span>
  </button>;
}
