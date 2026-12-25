"use client";

import { useState, type FormEvent } from "react";
import { Field, Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";

const REASONS = ["Copyright", "Private pictures or data", "Malware", "Illegal content", "Spam", "Something else"];

export default function Report({ slug }: { slug: string }) {
  const [sent, setSent] = useState(false);
  const { busy, error, run } = useAction();

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = { reason: form.get("reason"), message: String(form.get("message")).trim() || null };
    if (await run(() => api(`/public/files/${slug}/report`, { body }))) setSent(true);
  }

  return (
    <details>
      <summary>Something wrong with this file?</summary>
      {sent ? (
        <p>Thank you. Somebody will look at it.</p>
      ) : (
        <form className="form report" onSubmit={send}>
          <Field label="What is it?">
            <select name="reason">
              {REASONS.map((reason) => (
                <option key={reason}>{reason}</option>
              ))}
            </select>
          </Field>
          <Field label="What should we know?" hint="With a way to reach you, if you want an answer.">
            <textarea name="message" rows={3} maxLength={2000} />
          </Field>
          {error && <Notice kind="bad">{error}</Notice>}
          <div>
            <button className="plain" disabled={busy}>
              {busy ? "Sending…" : "Report the file"}
            </button>
          </div>
        </form>
      )}
    </details>
  );
}
