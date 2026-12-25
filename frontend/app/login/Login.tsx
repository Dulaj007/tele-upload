"use client";

import { useRouter } from "next/navigation";
import type { FormEvent } from "react";
import { Field, Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";

export default function Login() {
  const router = useRouter();
  const { busy, error, run } = useAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    if (await run(() => api("/auth/login", { body }))) router.push("/dashboard");
  }

  return (
    <form className="form" onSubmit={submit}>
      <Field label="Handle" hint="The name the bot told you when you signed up.">
        <input name="handle" autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={64} required />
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
