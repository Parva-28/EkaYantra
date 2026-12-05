"use client";

export function ThemeToggle() {
  function toggle() {
    const root = document.documentElement;
    const theme = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = theme;
    try { localStorage.setItem("ekayantra-theme", theme); } catch { /* Private browsing */ }
  }

  return <button className="theme-switch" type="button" onClick={toggle}>
    <span className="to-dark"><span aria-hidden="true">☾</span> Dark mode</span>
    <span className="to-light"><span aria-hidden="true">☀</span> Light mode</span>
  </button>;
}
