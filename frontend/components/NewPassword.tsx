"use client";

import { useState, type FormEvent } from "react";
import { useAction } from "@/lib/hooks";
import { Field, Notice } from "./ui";

type Props = {
  /** Lets password managers save the right pair. */
  handle: string;
  button: string;
  save: (password: string) => Promise<unknown>;
  minLength?: number;
};

/** One field that can be made visible, instead of typing the password twice. */
export default function NewPassword({ handle, button, save, minLength = 10 }: Props) {
  const [visible, setVisible] = useState(false);
  const { busy, error, run } = useAction();

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const password = String(new FormData(event.currentTarget).get("password"));
    void run(() => save(password));
  }

  return (
    <form className="form" onSubmit={submit}>
      <input className="sr" name="username" autoComplete="username" value={handle} readOnly tabIndex={-1} aria-hidden="true" />
      <Field label="New password" hint={`At least ${minLength} characters. Several words are easier to remember than signs.`}>
        <input name="password" type={visible ? "text" : "password"} autoComplete="new-password" minLength={minLength} maxLength={200} required />
      </Field>
      <label className="check">
        <input type="checkbox" checked={visible} onChange={(e) => setVisible(e.target.checked)} />
        Show the password
      </label>
      {error && <Notice kind="bad">{error}</Notice>}
      <div>
        <button className="beam" disabled={busy}>
          {busy ? "Saving…" : button}
        </button>
      </div>
    </form>
  );
}
