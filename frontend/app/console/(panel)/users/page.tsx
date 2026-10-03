"use client";

import Link from "next/link";
import { useState } from "react";
import { Pager, Search, Trouble } from "@/components/panel/parts";
import { date, money, number } from "@/lib/format";
import { useList } from "@/lib/hooks";

type User = { id: number; handle: string; telegram_username: string | null; status: string; file_count: number; lifetime_earned_usd: string; created_at: string };

export default function UsersPage() {
  const [q, setQ] = useState("");
  const { rows, total, data, pager, loading, error, reload } = useList<User>("/admin/users", { q });
  return (
    <>
      <h1>Users</h1>
      <div className="tools">
        <Search label="Handle or Telegram name" onSearch={setQ} />
      </div>
      {error && <Trouble error={error} retry={reload} />}
      {data && total === 0 && <p>Nobody found.</p>}
      {total > 0 && (
        <table className="table" aria-busy={loading}>
          <thead>
            <tr>
              <th>
                {number(total)} {total === 1 ? "user" : "users"}
              </th>
              <th>Telegram</th>
              <th className="right">Files</th>
              <th className="right">Earned</th>
              <th>Since</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((user) => (
              <tr key={user.id}>
                <td>
                  <Link href={`/console/users/${user.id}`}>
                    <b>{user.handle}</b>
                  </Link>{" "}
                  {user.status !== "active" && <span className="tag bad">Suspended</span>}
                </td>
                <td>{user.telegram_username ? `@${user.telegram_username}` : "no name"}</td>
                <td className="right num" data-name="Files">
                  {number(user.file_count)}
                </td>
                <td className="right num" data-name="Earned">
                  {money(user.lifetime_earned_usd)}
                </td>
                <td className="num" data-name="Since">
                  {date(user.created_at)}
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
