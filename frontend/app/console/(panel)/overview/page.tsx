"use client";

import Link from "next/link";
import { Stat, Trouble } from "@/components/panel/parts";
import { dateTime, money, number } from "@/lib/format";
import { useLoad } from "@/lib/hooks";

type Overview = {
  users: number;
  files: number;
  downloads_total: number;
  downloads_payable: number;
  paid_out_usd: string;
  pending_payout_usd: string;
  open_payouts: number;
  open_contact: number;
  open_reports: number;
  lost_files: number;
  processes: { name: string; alive: boolean; seen_at: string | null; problem: string | null }[];
};

const count = (n: number, one: string, many: string) => `${number(n)} ${n === 1 ? one : many}`;

export default function OverviewPage() {
  const { data, error, reload } = useLoad<Overview>("/admin/overview");
  if (error) return <Trouble error={error} retry={reload} />;
  if (!data) return <p className="soft">Loading…</p>;

  const waiting = [
    { n: data.open_reports, href: "/console/reports", text: count(data.open_reports, "file was reported", "files were reported") },
    { n: data.open_payouts, href: "/console/payouts", text: `${count(data.open_payouts, "payout", "payouts")} to send, ${money(data.pending_payout_usd)}` },
    { n: data.open_contact, href: "/console/messages", text: count(data.open_contact, "message to answer", "messages to answer") },
  ].filter((item) => item.n > 0);

  return (
    <>
      <h1>Overview</h1>
      <section>
        <h2>Waiting for you</h2>
        {waiting.length === 0 ? (
          <p>Nothing. All reports, payouts and messages are done.</p>
        ) : (
          <ul className="todo">
            {waiting.map((item) => (
              <li key={item.href}>
                <Link href={item.href}>{item.text}</Link>
              </li>
            ))}
          </ul>
        )}
      </section>
      <dl className="stats">
        <Stat name="Users">{number(data.users)}</Stat>
        <Stat name="Files" note={data.lost_files > 0 && `${number(data.lost_files)} not in the channel any more`}>
          {number(data.files)}
        </Stat>
        <Stat name="Deliveries" note={`${number(data.downloads_payable)} of them paid`}>
          {number(data.downloads_total)}
        </Stat>
        <Stat name="Paid out">{money(data.paid_out_usd)}</Stat>
      </dl>
      <section>
        <h2>Programs</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Program</th>
              <th>State</th>
              <th>Last sign of life</th>
            </tr>
          </thead>
          <tbody>
            {data.processes.map((process) => (
              <tr key={process.name}>
                <td>
                  <b>{process.name}</b>
                </td>
                <td>
                  <span className={`tag ${process.alive && !process.problem ? "good" : "bad"}`}>
                    {!process.alive ? "Not running" : process.problem ? "Has a problem" : "Running"}
                  </span>{" "}
                  {process.problem}
                </td>
                <td className="num" data-name="Seen">
                  {process.seen_at ? dateTime(process.seen_at) : "never"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
