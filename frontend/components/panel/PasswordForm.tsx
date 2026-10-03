"use client";

import { useState, type FormEvent } from "react";
import { Field, Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";

export default function PasswordForm({ path, handle, minLength }: { path: string; handle: string; minLength: number }) {
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = { current: new FormData(form).get("current"), password: new FormData(form).get("password") };
    setSaved(false);
    if (await run(() => api(path, { body }))) {
      setSaved(true);
      form.reset();
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <input className="sr" name="username" autoComplete="username" value={handle} readOnly tabIndex={-1} aria-hidden="true" />
      <Field label="Current password">
        <input name="current" type="password" autoComplete="current-password" maxLength={200} required />
      </Field>
      <Field label="New password" hint={`At least ${minLength} characters.`}>
        <input name="password" type="password" autoComplete="new-password" minLength={minLength} maxLength={200} required />
      </Field>
      {error && <Notice kind="bad">{error}</Notice>}
      {saved && <Notice kind="good">Saved. All other devices are signed out.</Notice>}
      <div>
        <button className="beam" disabled={busy}>
          {busy ? "Saving…" : "Change password"}
        </button>
      </div>
    </form>
  );
}
