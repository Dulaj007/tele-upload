"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Notice } from "@/components/ui";
import type { ApiError } from "@/lib/api";
import { extension } from "@/lib/format";

/** Instead of a list or a number that could not be loaded. */
export function Trouble({ error, retry }: { error: ApiError; retry: () => void }) {
  const admin = usePathname().startsWith("/console");
  return (
    <Notice kind="bad">
      {error.message}{" "}
      {error.status !== 401 ? (
        <button type="button" className="link" onClick={retry}>
          Try again
        </button>
      ) : admin ? (
        "Open the address of the admin login again."
      ) : (
        <Link href="/login">Sign in</Link>
      )}
    </Notice>
  );
}

/** Looks shortly after the last key, not on every one. */
export function Search({ label, onSearch }: { label: string; onSearch: (text: string) => void }) {
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  return (
    <input
      type="search"
      className="search"
      placeholder={label}
      aria-label={label}
      onChange={(event) => {
        const text = event.target.value;
        clearTimeout(timer.current);
        timer.current = setTimeout(() => onSearch(text), 250);
      }}
    />
  );
}

/** A choice between two or three views. */
export function Choice<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: Record<T, string>; onChange: (value: T) => void }) {
  const name = useId();
  return (
    <fieldset className="choice">
      <legend className="sr">{label}</legend>
      {(Object.keys(options) as T[]).map((option) => (
        <label key={option}>
          <input type="radio" name={name} checked={value === option} onChange={() => onChange(option)} />
          <span>{options[option]}</span>
        </label>
      ))}
    </fieldset>
  );
}

export function Pager({ page, pages, go }: { page: number; pages: number; go: (page: number) => void }) {
  if (pages < 2 && page === 0) return null;
  return (
    <nav className="actions" aria-label="Pages">
      <button type="button" className="plain" onClick={() => go(page - 1)} disabled={page === 0}>
        Back
      </button>
      <span className="num">
        Page {page + 1} of {Math.max(pages, 1)}
      </span>
      <button type="button" className="plain" onClick={() => go(page + 1)} disabled={page + 1 >= pages}>
        Next
      </button>
    </nav>
  );
}

export function Copy({ text, children }: { text: string; children: ReactNode }) {
  const [done, setDone] = useState(false);
  useEffect(() => {
    if (!done) return;
    const timer = setTimeout(() => setDone(false), 1600);
    return () => clearTimeout(timer);
  }, [done]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setDone(true);
    } catch {
      window.prompt("Copy this:", text); // The browser refused, for example without https
    }
  }
  return (
    <button type="button" className="plain" onClick={copy}>
      <span aria-live="polite">{done ? "Copied" : children}</span>
    </button>
  );
}

/** Rendered only while it is open. */
export function Dialog({ title, close, children }: { title: string; close: () => void; children: ReactNode }) {
  const box = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const dialog = box.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      ref={box}
      aria-labelledby={id}
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
    >
      <h2 id={id}>{title}</h2>
      {children}
    </dialog>
  );
}

/** A file name with its type on a crate, like on the boats. */
export function FileName({ name, children }: { name: string; children?: ReactNode }) {
  return (
    <div className="file">
      <span className="crate" aria-hidden="true">
        {extension(name)}
      </span>
      <div>
        <b>{name}</b>
        {children}
      </div>
    </div>
  );
}

export function Stat({ name, children, note }: { name: string; children: ReactNode; note?: ReactNode }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd className="big num">{children}</dd>
      {note && <dd className="soft">{note}</dd>}
    </div>
  );
}
