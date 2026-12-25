"use client";

import { useRouter } from "next/navigation";
import type { FormEvent } from "react";
import { Field, Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";

export default function AdminLogin() {
  const router = useRouter();
  const { busy, error, run } = useAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    if (await run(() => api("/admin/login", { body }))) router.push("/console/overview");
  }

  return (
    <form className="form" onSubmit={submit}>
      <Field label="Username">
        <input name="username" autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={64} required />
      </Field>
      <Field label="Password">
        <input name="password" type="password" autoComplete="current-password" maxLength={200} required />
      </Field>
      {error && <Notice kind="bad">{error}</Notice>}
      <div>
        <button className="beam" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </div>
    </form>
  );
}
