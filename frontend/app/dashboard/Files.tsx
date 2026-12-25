"use client";

import Link from "next/link";
import { useState } from "react";
import Confirm from "@/components/panel/Confirm";
import { Choice, Copy, FileName, Pager, Search, Trouble } from "@/components/panel/parts";
import { Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { bytes, date, money, number } from "@/lib/format";
import { useAction, useList } from "@/lib/hooks";

type FileRow = {
  slug: string;
  name: string;
  size_bytes: number;
  download_count: number;
  earned_usd: string;
  created_at: string;
  share_url: string;
  lost: boolean;
  kept_until: string | null;
};

export default function Files({ bot }: { bot: string }) {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("newest");
  const [view, setView] = useState<"files" | "deleted">("files");
  const [doomed, setDoomed] = useState<FileRow | null>(null);
  const deleted = view === "deleted";
  const { rows, total, pager, loading, error, data, reload } = useList<FileRow>("/files", { q, sort, deleted });
  const { busy, error: problem, run } = useAction();

  async function restore(file: FileRow) {
    if (await run(() => api(`/files/${file.slug}/restore`, { method: "POST" }))) reload();
  }

  return (
    <>
      <div className="head">
        <h1>Your files</h1>
        <a className="beam" href={`https://t.me/${bot}`} target="_blank" rel="noreferrer">
          Upload in Telegram
        </a>
      </div>
      <div className="tools">
        <Search label="Search your files" onSearch={setQ} />
        <select aria-label="Order" value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="newest">Newest first</option>
          <option value="downloads">Most downloads first</option>
          <option value="size">Largest first</option>
        </select>
        <Choice label="Show" value={view} options={{ files: "Files", deleted: "Deleted" }} onChange={setView} />
      </div>

      {problem && <Notice kind="bad">{problem}</Notice>}
      {error ? (
        <Trouble error={error} retry={reload} />
      ) : data && total === 0 ? (
        <Empty searching={q !== ""} deleted={deleted} />
      ) : (
        <>
          <table className="table" aria-busy={loading}>
            <thead>
              <tr>
                <th>{data ? `${number(total)} ${total === 1 ? "file" : "files"}` : "Loading…"}</th>
                <th className="right">Downloads</th>
                <th className="right">Earned</th>
                <th>{deleted ? "Kept until" : "Uploaded"}</th>
                <th>
                  <span className="sr">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((file) => (
                <tr key={file.slug}>
                  <td>
                    <FileName name={file.name}>
                      <small className="num">{bytes(file.size_bytes)}</small>
                      {file.lost && <span className="tag bad">Not in Telegram any more. Please upload it again.</span>}
                    </FileName>
                  </td>
                  <td className="right num" data-name="Downloads">
                    {number(file.download_count)}
                  </td>
                  <td className="right num" data-name="Earned">
                    {money(file.earned_usd)}
                  </td>
                  <td className="num" data-name={deleted ? "Kept until" : ""}>
                    {date(file.kept_until ?? file.created_at)}
                  </td>
                  <td>
                    <div className="actions">
                      {deleted ? (
                        <button type="button" className="plain" onClick={() => restore(file)} disabled={busy}>
                          Bring back
                        </button>
                      ) : (
                        <>
                          <Copy text={file.share_url}>Copy link</Copy>
                          <button type="button" className="plain danger" onClick={() => setDoomed(file)} aria-label={`Delete ${file.name}`}>
                            Delete
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager {...pager} />
        </>
      )}

      {doomed && (
        <Confirm title="Delete this file?" button="Delete the file" danger act={() => api(`/files/${doomed.slug}`, { method: "DELETE" })} done={reload} close={() => setDoomed(null)}>
          <p>
            The link to <b>{doomed.name}</b> stops working at once. You can bring the file back for a week. What it earned stays yours.
          </p>
        </Confirm>
      )}
    </>
  );
}

function Empty({ searching, deleted }: { searching: boolean; deleted: boolean }) {
  if (searching) return <p>No file with that name.</p>;
  if (deleted) return <p>Nothing here. Deleted files stay for a week, then they are gone.</p>;
  return (
    <p>
      No files yet. <Link href="/upload">Send the first one to the bot</Link>, and its link appears here.
    </p>
  );
}
