import type { ReactNode } from "react";

const shapes = {
  home: <path d="M4 11 12 4l8 7v9h-5v-6H9v6H4z" />,
  create: <><circle cx="12" cy="12" r="9" /><path d="M12 8v8M8 12h8" /></>,
  library: <><rect x="4" y="4" width="7" height="7" rx="1.5" /><rect x="13" y="4" width="7" height="7" rx="1.5" /><rect x="4" y="13" width="7" height="7" rx="1.5" /><rect x="13" y="13" width="7" height="7" rx="1.5" /></>,
  method: <><circle cx="12" cy="12" r="9" /><path d="m8 12 3 3 5-6" /></>,
  models: <><rect x="7" y="7" width="10" height="10" rx="2" /><path d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4" /></>,
  generate: <path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18" />,
  reproduce: <path d="M20 11a8 8 0 1 0-2 6M20 5v6h-6" />,
  verify: <><path d="M12 3 5 6v6c0 5 3.5 8 7 9 3.5-1 7-4 7-9V6z" /><path d="m9 12 2 2 4-4" /></>,
  evaluate: <path d="M5 20V11M12 20V4M19 20v-6" />,
  teach: <><path d="M3 9 12 5l9 4-9 4z" /><path d="M7 11v4c0 1.5 2.2 3 5 3s5-1.5 5-3v-4M21 9v5" /></>,
} satisfies Record<string, ReactNode>;

export type IconName = keyof typeof shapes;

/** Decorative line icon. The text beside it carries the meaning. */
export function Icon({ name }: { name: IconName }) {
  return <svg className="icon" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{shapes[name]}</svg>;
}
