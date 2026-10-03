"use client";

import Link from "next/link";
import { useState } from "react";
import Confirm from "@/components/panel/Confirm";
import { FileName, Pager, Search, Trouble } from "@/components/panel/parts";
import { Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { bytes, date, number } from "@/lib/format";
import { useAction, useList } from "@/lib/hooks";

type FileRow = {
  slug: string;
  original_name: string;
  owner_id: number;
  owner_handle: string;
  size_bytes: number;
  download_count: number;
  lost: boolean;
  deleted_at: string | null;
  restorable: boolean;
  created_at: string;
  telegram_link: string;
};

/** All files, or those of one user. */
export default function FileTable({ owner }: { owner?: number }) {
  const [q, setQ] = useState("");
  const [doomed, setDoomed] = useState<FileRow | null>(null);
  const { rows, total, data, pager, loading, error, reload } = useList<FileRow>("/admin/files", owner ? { q, owner } : { q });
  const { busy, error: problem, run } = useAction();

  async function restore(file: FileRow) {
    if (await run(() => api(`/admin/files/${file.slug}/restore`, { method: "POST" }))) reload();
  }

  return (
    <>
      <div className="tools">
        <Search label={owner ? "Name or share link" : "Name, handle or share link"} onSearch={setQ} />
      </div>
      {problem && <Notice kind="bad">{problem}</Notice>}
      {error && <Trouble error={error} retry={reload} />}
      {data && total === 0 && <p>No files found.</p>}
      {total > 0 && (
        <table className="table" aria-busy={loading}>
          <thead>
            <tr>
              <th>
                {number(total)} {total === 1 ? "file" : "files"}
              </th>
              {!owner && <th>Owner</th>}
              <th className="right">Downloads</th>
              <th>Uploaded</th>
              <th>
                <span className="sr">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((file) => (
              <tr key={file.slug}>
                <td>
                  <FileName name={file.original_name}>
                    <small className="num">{bytes(file.size_bytes)}</small>
                    {file.deleted_at && <span className="tag bad">Deleted {date(file.deleted_at)}</span>}
                    {!file.deleted_at && file.lost && <span className="tag bad">Not in the channel any more</span>}
                  </FileName>
                </td>
                {!owner && (
                  <td>
                    <Link href={`/console/users/${file.owner_id}`}>{file.owner_handle}</Link>
                  </td>
                )}
                <td className="right num" data-name="Downloads">
                  {number(file.download_count)}
                </td>
                <td className="num">{date(file.created_at)}</td>
                <td>
                  <div className="actions">
                    <a className="plain" href={file.telegram_link} target="_blank" rel="noreferrer">
                      In the channel
                    </a>
                    {file.restorable && (
                      <button type="button" className="plain" onClick={() => restore(file)} disabled={busy}>
                        Bring back
                      </button>
                    )}
                    {!file.deleted_at && (
                      <button type="button" className="plain danger" onClick={() => setDoomed(file)} aria-label={`Delete ${file.original_name}`}>
                        Delete
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <Pager {...pager} />
      {doomed && (
        <Confirm title="Delete this file?" button="Delete the file" danger act={() => api(`/admin/files/${doomed.slug}/delete`, { method: "POST" })} done={reload} close={() => setDoomed(null)}>
          <p>
            <b className="address">{doomed.original_name}</b> by {doomed.owner_handle}. The link stops working at once. It can be brought back
            for a few days, also by its owner. If it must stay away, suspend the owner as well.
          </p>
        </Confirm>
      )}
    </>
  );
}
