"use client";

import Link from "next/link";
import DaysChart, { type Day } from "@/components/panel/DaysChart";
import { Pager, Stat, Trouble } from "@/components/panel/parts";
import type { Summary } from "@/lib/earnings";
import { country, dateTime, money, number } from "@/lib/format";
import { useList, useLoad } from "@/lib/hooks";

type Download = { file_name: string; country_code: string | null; payable: boolean; reason: string | null; amount_usd: string; created_at: string };

export default function Earnings({ holdDays, repeatHours }: { holdDays: number; repeatHours: number }) {
  const summary = useLoad<Summary>("/earnings/summary");
  const days = useLoad<Day[]>("/earnings/days");
  const history = useList<Download>("/earnings/history");
  const reasons: Record<string, string> = {
    own: "Your own download",
    bot: "Looked like a script",
    repeat: `Same person within ${repeatHours} hours`,
    void: "Taken back with a rejected payout",
  };

  if (summary.error) return <Trouble error={summary.error} retry={summary.reload} />;
  const sums = summary.data;
  return (
    <>
      <div className="head">
        <h1>Earnings</h1>
        <Link className="beam" href="/dashboard/payouts">
          Ask for a payout
        </Link>
      </div>
      <dl className="stats">
        <Stat name="Available" note="Ready for a payout">
          {sums ? money(sums.available_usd) : "…"}
        </Stat>
        <Stat name="Held back" note={`Free ${holdDays} days after the download`}>
          {sums ? money(sums.held_usd) : "…"}
        </Stat>
        <Stat name="All time" note={sums && `${money(sums.paid_usd)} of it paid out`}>
          {sums ? money(sums.lifetime_usd) : "…"}
        </Stat>
        <Stat name="Paid downloads" note={sums && `of ${number(sums.downloads_total)} deliveries`}>
          {sums ? number(sums.downloads_payable) : "…"}
        </Stat>
      </dl>

      {days.data && <DaysChart days={days.data} />}

      <section>
        <h2>Every download</h2>
        {history.error ? (
          <Trouble error={history.error} retry={history.reload} />
        ) : history.data && history.total === 0 ? (
          <p>Nothing yet. The first download appears here as soon as the file has arrived.</p>
        ) : (
          <>
            <table className="table" aria-busy={history.loading}>
              <thead>
                <tr>
                  <th>File</th>
                  <th>Country</th>
                  <th>When</th>
                  <th className="right">Earned</th>
                </tr>
              </thead>
              <tbody>
                {history.rows.map((row, i) => (
                  <tr key={`${row.created_at}${i}`}>
                    <td className="address">{row.file_name}</td>
                    <td>{country(row.country_code)}</td>
                    <td className="num">{dateTime(row.created_at)}</td>
                    <td className="right num">{row.payable ? money(row.amount_usd) : <span className="soft">{reasons[row.reason ?? ""] ?? "Not counted"}</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pager {...history.pager} />
          </>
        )}
      </section>
    </>
  );
}
