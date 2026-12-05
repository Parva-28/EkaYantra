"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ViewTransition } from "react";
import { ThemeToggle } from "./ThemeToggle";

const navigation = [
  ["/", "Workspace"],
  ["/experiments/new", "Create experiment"],
  ["/tasks", "Task library"],
  ["/method", "Method"],
  ["/models", "Models"],
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const view = path === "/" ? "overview" : path.startsWith("/experiments/new") ? "create" : path.split("/")[1];

  return (
    <div className="workspace emerald-shell" data-view={view}>
      <a className="skip-link" href="#content">Skip to content</a>
      <header className="workspace-header" style={{ viewTransitionName: "site-header" }}>
        <Link href="/" className="brand">
          <svg viewBox="0 0 32 28" width="32" height="28" fill="currentColor" aria-hidden="true">
            <path d="M16 5 4 23h24L16 5Z" fill="none" stroke="currentColor" strokeWidth="1.7" />
            <circle cx="16" cy="5" r="4.5" />
            <circle cx="4.5" cy="23" r="4.5" />
            <circle cx="27.5" cy="23" r="4.5" />
          </svg>
          EkaYantra
        </Link>
        <nav aria-label="Workspace navigation">
          {navigation.map(([href, label]) => (
            <Link key={href} href={href} data-tour={{ "/experiments/new": "create", "/tasks": "library", "/method": "method" }[href]} className={href === "/experiments/new" ? "nav-create" : undefined}
              aria-current={path === href || (href !== "/" && path.startsWith(href + "/")) ? "page" : undefined}>
              {href === "/experiments/new" && <span aria-hidden="true">+</span>}
              {label}
            </Link>
          ))}
        </nav>
        <ThemeToggle />
      </header>
      <main id="content" tabIndex={-1} className="work-main">
        <ViewTransition key={path} enter="page-in" exit="page-out" default="none">
          <div className="work-page">{children}</div>
        </ViewTransition>
      </main>
    </div>
  );
}

