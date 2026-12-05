"use client";

import { Children, isValidElement, useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { CSSProperties, KeyboardEvent, ReactNode } from "react";
import { createPortal } from "react-dom";

type Option = { value: string; label: ReactNode; text: string };

export type SelectProps = {
  id?: string;
  value: string | number;
  disabled?: boolean;
  "aria-label"?: string;
  onChange: (event: { target: { value: string } }) => void;
  children: ReactNode;
};

const SEARCH_FROM = 9;
const COLUMNS_FROM = 11;
const EDGE = 12;

function readOptions(children: ReactNode): Option[] {
  return Children.toArray(children).flatMap(child => {
    if (!isValidElement<{ value?: string | number; children?: ReactNode }>(child)) return [];
    const text = Children.toArray(child.props.children).join("");
    return [{ value: String(child.props.value ?? text), label: child.props.children, text }];
  });
}

/** Where the list opens: under the button when it fits, otherwise on the side with more room. */
function place(button: HTMLElement, wide: boolean): CSSProperties {
  const box = button.getBoundingClientRect();
  const width = Math.min(Math.max(box.width, wide ? 540 : 240), window.innerWidth - EDGE * 2);
  const left = Math.max(EDGE, Math.min(box.left, window.innerWidth - width - EDGE));
  const below = window.innerHeight - box.bottom - EDGE - 6;
  const above = box.top - EDGE - 6;
  return below >= 280 || below >= above
    ? { left, width, top: box.bottom + 6, maxHeight: Math.min(below, 420) }
    : { left, width, bottom: window.innerHeight - box.top + 6, maxHeight: Math.min(above, 420) };
}

/** A themed replacement for the native select. Options are written as ordinary <option> children. */
export function Select({ id, value, disabled, onChange, children, "aria-label": label }: SelectProps) {
  const options = readOptions(children);
  const selected = options.find(option => option.value === String(value)) ?? options[0];
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const [style, setStyle] = useState<CSSProperties>({});
  const button = useRef<HTMLButtonElement>(null);
  const popup = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLElement | null>(null);
  const listId = useId();
  const searchable = options.length >= SEARCH_FROM;
  const wide = options.length >= COLUMNS_FROM;
  const shown = options.filter(option => option.text.toLowerCase().includes(query.trim().toLowerCase()));
  const current = Math.min(active, shown.length - 1);

  const close = useCallback((refocus: boolean) => {
    setOpen(false);
    if (refocus) button.current?.focus({ preventScroll: true });
  }, []);

  function show() {
    if (!button.current) return;
    setQuery("");
    setActive(Math.max(0, options.findIndex(option => option === selected)));
    setStyle(place(button.current, wide));
    field.current = button.current.closest("label") ?? (id ? document.querySelector(`label[for="${id}"]`) : null);
    setOpen(true);
  }

  function choose(option: Option) {
    close(true);
    if (option.value !== String(value)) onChange({ target: { value: option.value } });
  }

  // A hidden or removed page must not leave its list floating over the next one.
  useLayoutEffect(() => () => setOpen(false), []);

  useEffect(() => {
    if (!open) return;
    // On touch screens, focusing the search box would raise the keyboard over the list.
    const touch = window.matchMedia("(pointer: coarse)").matches;
    popup.current?.querySelector<HTMLElement>(touch ? "[role=listbox]" : "[data-focus]")?.focus({ preventScroll: true });
    function outside(event: Event) {
      const target = event.target as Node;
      if (!popup.current?.contains(target) && !button.current?.contains(target) && !field.current?.contains(target)) close(false);
    }
    function follow() {
      if (button.current) setStyle(place(button.current, wide));
    }
    document.addEventListener("pointerdown", outside);
    window.addEventListener("resize", follow);
    window.addEventListener("scroll", follow, true);
    return () => {
      document.removeEventListener("pointerdown", outside);
      window.removeEventListener("resize", follow);
      window.removeEventListener("scroll", follow, true);
    };
  }, [open, wide, close]);

  useEffect(() => {
    if (open) popup.current?.querySelector('[data-active="true"]')?.scrollIntoView({ block: "nearest" });
  }, [open, current]);

  function onKeyDown(event: KeyboardEvent) {
    const moves: Record<string, number> = { ArrowDown: current + 1, ArrowUp: current - 1, Home: 0, End: shown.length - 1 };
    if (event.key in moves) {
      event.preventDefault();
      setActive(Math.max(0, Math.min(moves[event.key], shown.length - 1)));
    } else if (event.key === "Enter" || (event.key === " " && !searchable)) {
      event.preventDefault();
      if (shown[current]) choose(shown[current]);
    } else if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      close(true);
    } else if (event.key === "Tab") {
      close(true);
    } else if (!searchable && event.key.length === 1) {
      const next = shown.findIndex(option => option.text.toLowerCase().startsWith(event.key.toLowerCase()));
      if (next >= 0) setActive(next);
    }
  }

  const activeId = current >= 0 ? `${listId}-${current}` : undefined;

  return <>
    <button ref={button} id={id} type="button" role="combobox" className="ey-select" disabled={disabled}
      aria-label={label} aria-haspopup="listbox" aria-expanded={open} aria-controls={open ? listId : undefined}
      onClick={() => open ? close(false) : show()}
      onKeyDown={event => { if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); show(); } }}>
      <span className="ey-select-value">{selected?.label}</span>
      <svg className="ey-select-chevron" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
        <path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </button>
    {open && createPortal(<>
      <div className="ey-pop-shade" aria-hidden="true" />
      <div ref={popup} className="ey-pop" style={style} onKeyDown={onKeyDown}>
        {searchable && <div className="ey-pop-search">
          <input data-focus type="search" placeholder={`Search ${options.length} options`} aria-label="Search options"
            aria-controls={listId} aria-activedescendant={activeId} value={query}
            onChange={event => { setQuery(event.target.value); setActive(0); }} />
        </div>}
        <ul id={listId} role="listbox" className={wide ? "ey-pop-list ey-pop-columns" : "ey-pop-list"}
          tabIndex={-1} aria-activedescendant={activeId} {...(searchable ? {} : { "data-focus": true })}>
          {shown.map((option, index) => <li key={option.value} id={`${listId}-${index}`} role="option"
            aria-selected={option === selected} data-active={index === current}
            style={{ "--order": Math.min(index, 8) } as CSSProperties}
            onPointerMove={() => setActive(index)} onClick={() => choose(option)}>
            <span>{option.label}</span>
            <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
              <path d="m3.5 8.5 3 3 6-7" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </li>)}
        </ul>
        {shown.length === 0 && <p className="ey-pop-empty" role="status">No option matches “{query}”.</p>}
      </div>
    </>, document.body)}
  </>;
}
