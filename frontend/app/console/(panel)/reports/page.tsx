"use client";

import Link from "next/link";
import { useState } from "react";
import Confirm from "@/components/panel/Confirm";
import { Choice, Pager, Trouble } from "@/components/panel/parts";
import { Field } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useList } from "@/lib/hooks";

type Report = {
  id: number;
  slug: string;
  file_name: string;
  file_deleted: boolean;
  telegram_link: string;
  owner_id: number;
  owner_handle: string;
  reason: string;
  message: string | null;
  created_at: string;
  resolved_at: string | null;
  resolution: string | null;
};

export default function ReportsPage() {
  const [view, setView] = useState<"open" | "done">("open");
  const [report, setReport] = useState<Report | null>(null);
  const { rows, total, data, pager, error, reload } = useList<Report>("/admin/file-reports", { done: view === "done" });
  return (
    <>
      <div className="head">
        <h1>Reports</h1>
        <Choice label="Show" value={view} options={{ open: "Open", done: "Done" }} onChange={setView} />
      </div>
      {error && <Trouble error={error} retry={reload} />}
      {data && total === 0 && <p>{view === "open" ? "No open reports." : "None yet."}</p>}
      <div className="cards">
        {rows.map((row) => (
          <article key={row.id} className="card">
            <div className="head">
              <div>
                <h3>{row.reason}</h3>
                <p>
                  {row.file_name} by <Link href={`/console/users/${row.owner_id}`}>{row.owner_handle}</Link>{" "}
                  {row.file_deleted && <span className="tag">File deleted</span>}
                </p>
              </div>
              <p className="soft num">{dateTime(row.created_at)}</p>
            </div>
            {row.message && <p className="message">{row.message}</p>}
            {row.resolved_at ? (
              <p className="soft">
                Done on {dateTime(row.resolved_at)}
                {row.resolution && `: ${row.resolution}`}
              </p>
            ) : (
              <div className="actions">
                <button type="button" className="beam small" onClick={() => setReport(row)}>
                  Decide
                </button>
                <a className="plain" href={row.telegram_link} target="_blank" rel="noreferrer">
                  Look at the file in the channel
                </a>
              </div>
            )}
          </article>
        ))}
      </div>
      <Pager {...pager} />
      {report && (
        <Confirm
          title={`${report.reason}: ${report.file_name}`}
          button="Close the report"
          act={(form) => api(`/admin/file-reports/${report.id}/resolve`, { body: { resolution: String(form.get("resolution")) || null, delete_file: form.has("delete") } })}
          done={reload}
          close={() => setReport(null)}
        >
          {!report.file_deleted && (
            <label className="check">
              <input type="checkbox" name="delete" />
              <span>Delete the file. Its link stops working at once.</span>
            </label>
          )}
          <Field label="Note" hint="Only admins see it.">
            <textarea name="resolution" rows={3} maxLength={500} />
          </Field>
        </Confirm>
      )}
    </>
  );
}
