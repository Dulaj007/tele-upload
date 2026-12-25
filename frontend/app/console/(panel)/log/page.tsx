"use client";

import { Pager, Trouble } from "@/components/panel/parts";
import { dateTime } from "@/lib/format";
import { useList } from "@/lib/hooks";

type Entry = { id: number; admin: string | null; action: string; target: string; note: string | null; created_at: string };

export default function LogPage() {
  const { rows, total, data, pager, loading, error, reload } = useList<Entry>("/admin/log", {}, 50);
  return (
    <>
      <div>
        <h1>Log</h1>
        <p className="soft">Everything admins changed: money, accounts and files.</p>
      </div>
      {error && <Trouble error={error} retry={reload} />}
      {data && total === 0 && <p>Nothing was changed yet.</p>}
      {total > 0 && (
        <table className="table compact" aria-busy={loading}>
          <thead>
            <tr>
              <th>When</th>
              <th>Who</th>
              <th>What</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((entry) => (
              <tr key={entry.id}>
                <td className="num">{dateTime(entry.created_at)}</td>
                <td>{entry.admin ?? "removed admin"}</td>
                <td className="address">
                  {entry.action} <b>{entry.target}</b> <span className="soft">{entry.note}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <Pager {...pager} />
    </>
  );
}
