"use client";

import type { FormEvent, ReactNode } from "react";
import { Notice } from "@/components/ui";
import { useAction } from "@/lib/hooks";
import { Dialog } from "./parts";

type Props = {
  title: string;
  /** What the button says: the thing it does, never just "OK". */
  button: string;
  danger?: boolean;
  /** Fields inside `children` arrive here. */
  act: (form: FormData) => Promise<unknown>;
  done: () => void;
  close: () => void;
  children?: ReactNode;
};

/** A question before something happens. Stays open with the reason when it did not work. */
export default function Confirm({ title, button, danger, act, done, close, children }: Props) {
  const { busy, error, run } = useAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (await run(() => act(form))) {
      close();
      done();
    }
  }

  return (
    <Dialog title={title} close={close}>
      <form className="form" onSubmit={submit}>
        {children}
        {error && <Notice kind="bad">{error}</Notice>}
        <div className="actions">
          <button className={danger ? "plain danger" : "beam"} disabled={busy}>
            {busy ? "One moment…" : button}
          </button>
          <button type="button" className="link" onClick={close}>
            Cancel
          </button>
        </div>
      </form>
    </Dialog>
  );
}
