"use client";

import { useState } from "react";
import Confirm from "@/components/panel/Confirm";
import { Stat, Trouble } from "@/components/panel/parts";
import { api } from "@/lib/api";
import { country, date, money, number } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import FileTable from "../../files/FileTable";

type Detail = {
  id: number;
  handle: string;
  telegram_id: number;
  telegram_username: string | null;
  status: string;
  created_at: string;
  available_usd: string;
  held_usd: string;
  lifetime_usd: string;
  countries: { country_code: string | null; downloads: number; amount_usd: string }[];
};

export default function User({ id }: { id: number }) {
  const { data: user, error, reload } = useLoad<Detail>(`/admin/users/${id}`);
  const [asking, setAsking] = useState(false);
  if (error) return <Trouble error={error} retry={reload} />;
  if (!user) return <p className="soft">Loading…</p>;
  const active = user.status === "active";

  return (
    <>
      <div className="head">
        <div>
          <h1>{user.handle}</h1>
          <p className="soft num">
            {user.telegram_username && `@${user.telegram_username}, `}Telegram ID {user.telegram_id}, since {date(user.created_at)}{" "}
            {!active && <span className="tag bad">Suspended</span>}
          </p>
        </div>
        <button type="button" className={active ? "plain danger" : "plain"} onClick={() => setAsking(true)}>
          {active ? "Suspend" : "Lift the suspension"}
        </button>
      </div>
      <dl className="stats">
        <Stat name="Available">{money(user.available_usd)}</Stat>
        <Stat name="Held back">{money(user.held_usd)}</Stat>
        <Stat name="All time">{money(user.lifetime_usd)}</Stat>
      </dl>
      {user.countries.length > 0 && (
        <section>
          <h2>Where the downloads come from</h2>
          <table className="table compact">
            <thead>
              <tr>
                <th>Country</th>
                <th className="right">Downloads</th>
                <th className="right">Earned</th>
              </tr>
            </thead>
            <tbody>
              {user.countries.map((row) => (
                <tr key={row.country_code}>
                  <td>{country(row.country_code)}</td>
                  <td className="right num">{number(row.downloads)}</td>
                  <td className="right num">{money(row.amount_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      <section>
        <h2>Files</h2>
        <FileTable owner={user.id} />
      </section>
      {asking && (
        <Confirm
          title={active ? `Suspend ${user.handle}?` : `Let ${user.handle} back in?`}
          button={active ? "Suspend the account" : "Lift the suspension"}
          danger={active}
          act={() => api(`/admin/users/${user.id}/${active ? "suspend" : "unsuspend"}`, { method: "POST" })}
          done={reload}
          close={() => setAsking(false)}
        >
          <p>
            {active
              ? "All links stop working and nobody can sign in or upload with this account. You can take it back any time."
              : "The links work again, and the user can sign in and upload."}
          </p>
        </Confirm>
      )}
    </>
  );
}
