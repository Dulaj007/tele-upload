"use client";

import { useState, type FormEvent } from "react";
import { Field, Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";

export default function Contact() {
  const [sent, setSent] = useState(false);
  const { busy, error, run } = useAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    if (await run(() => api("/public/contact", { body }))) setSent(true);
  }

  if (sent) return <Notice kind="good">Your message is with us. Thank you.</Notice>;
  return (
    <form className="form" onSubmit={submit}>
      <Field label="Your name">
        <input name="name" autoComplete="name" maxLength={120} required />
      </Field>
      <Field label="Your email address">
        <input name="email" type="email" autoComplete="email" maxLength={254} required />
      </Field>
      <Field label="Message">
        <textarea name="message" rows={6} maxLength={4000} required />
      </Field>
      {error && <Notice kind="bad">{error}</Notice>}
      <div>
        <button className="beam" disabled={busy}>
          {busy ? "Sending…" : "Send"}
        </button>
      </div>
    </form>
  );
}
