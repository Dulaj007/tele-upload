"use client";

import { useState } from "react";
import { Choice, Pager, Trouble } from "@/components/panel/parts";
import { Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useAction, useList } from "@/lib/hooks";

type Message = { id: number; name: string; email: string; message: string; created_at: string; resolved_at: string | null };

export default function MessagesPage() {
  const [view, setView] = useState<"open" | "done">("open");
  const { rows, total, data, pager, error, reload } = useList<Message>("/admin/contact-messages", { done: view === "done" });
  const { busy, error: problem, run } = useAction();

  async function finish(message: Message) {
    if (await run(() => api(`/admin/contact-messages/${message.id}/resolve`, { method: "POST" }))) reload();
  }

  return (
    <>
      <div className="head">
        <h1>Messages</h1>
        <Choice label="Show" value={view} options={{ open: "Open", done: "Done" }} onChange={setView} />
      </div>
      {error && <Trouble error={error} retry={reload} />}
      {problem && <Notice kind="bad">{problem}</Notice>}
      {data && total === 0 && <p>{view === "open" ? "No open messages." : "None yet."}</p>}
      <div className="cards">
        {rows.map((row) => (
          <article key={row.id} className="card">
            <div className="head">
              <div>
                <h3>{row.name}</h3>
                <p>{row.email}</p>
              </div>
              <p className="soft num">{dateTime(row.created_at)}</p>
            </div>
            <p className="message">{row.message}</p>
            {row.resolved_at ? (
              <p className="soft">Done on {dateTime(row.resolved_at)}</p>
            ) : (
              <div className="actions">
                <a className="beam small" href={`mailto:${encodeURIComponent(row.email)}?subject=${encodeURIComponent("Your message to Tele Upload")}`}>
                  Answer by email
                </a>
                <button type="button" className="plain" onClick={() => finish(row)} disabled={busy}>
                  Mark as done
                </button>
              </div>
            )}
          </article>
        ))}
      </div>
      <Pager {...pager} />
    </>
  );
}
