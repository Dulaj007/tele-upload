"use client";

import { useState } from "react";
import Confirm from "@/components/panel/Confirm";
import { Trouble } from "@/components/panel/parts";
import { Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { feeOf, feeText, type Method, type Summary } from "@/lib/earnings";
import { date, money } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import AddMethod from "./AddMethod";

type Payout = {
  id: number;
  method_name: string;
  account_identifier: string;
  amount_net_usd: string;
  fee_usd: string;
  status: "pending" | "paid" | "rejected";
  requested_at: string;
  resolved_at: string | null;
  reference: string | null;
  note: string | null;
};

const STATUS = {
  pending: { name: "Waiting", tone: "" },
  paid: { name: "Paid", tone: "good" },
  rejected: { name: "Rejected", tone: "bad" },
};

export default function PayoutsPage() {
  const summary = useLoad<Summary>("/earnings/summary");
  const methods = useLoad<Method[]>("/earnings/payment-methods");
  const payouts = useLoad<Payout[]>("/earnings/payouts");
  const [open, setOpen] = useState<"request" | "add" | null>(null);
  const [leaving, setLeaving] = useState<Method | null>(null);
  const { busy, error, run } = useAction();

  const problem = summary.error ?? methods.error ?? payouts.error;
  if (problem) return <Trouble error={problem} retry={() => [summary, methods, payouts].forEach((part) => part.reload())} />;
  if (!summary.data || !methods.data || !payouts.data) return <p className="soft">Loading…</p>;

  const available = Number(summary.data.available_usd);
  const chosen = methods.data.find((method) => method.is_default);
  const fee = chosen ? feeOf(available, chosen) : 0;
  const obstacle = !chosen
    ? "Add a payment method first."
    : !chosen.is_active
      ? `${chosen.method_name} is not offered any more. Choose another payment method.`
      : available < Number(chosen.min_payout_usd)
        ? `${chosen.method_name} is paid from ${money(chosen.min_payout_usd)} on.`
        : null;

  async function makeDefault(method: Method) {
    if (await run(() => api(`/earnings/payment-methods/${method.id}/default`, { method: "POST" }))) methods.reload();
  }

  return (
    <>
      <h1>Payouts</h1>
      <div className="card">
        <div className="head">
          <div>
            <p className="soft">Available now</p>
            <p className="big num">{money(available)}</p>
            {chosen && !obstacle && (
              <p className="soft">
                {money(available - fee)} after the fee, to your {chosen.method_name}
              </p>
            )}
          </div>
          <button type="button" className="beam" disabled={obstacle !== null} onClick={() => setOpen("request")}>
            Ask for a payout
          </button>
        </div>
        {obstacle && <p>{obstacle}</p>}
      </div>

      <section>
        <div className="head">
          <h2>Payment methods</h2>
          <button type="button" className="plain" onClick={() => setOpen("add")}>
            Add one
          </button>
        </div>
        {error && <Notice kind="bad">{error}</Notice>}
        {methods.data.length === 0 ? (
          <p>None yet. Without one there is nowhere to send the money.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Method</th>
                <th>Address or account</th>
                <th>Fee</th>
                <th>Smallest payout</th>
                <th>
                  <span className="sr">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {methods.data.map((method) => (
                <tr key={method.id}>
                  <td>
                    <b>{method.method_name}</b> {method.is_default && <span className="tag good">Used for payouts</span>}{" "}
                    {!method.is_active && <span className="tag bad">Not offered any more</span>}
                  </td>
                  <td className="address">{method.account_identifier}</td>
                  <td className="num" data-name="Fee">
                    {feeText(method)}
                  </td>
                  <td className="num" data-name="From">
                    {money(method.min_payout_usd)}
                  </td>
                  <td>
                    <div className="actions">
                      {!method.is_default && method.is_active && (
                        <button type="button" className="plain" disabled={busy} onClick={() => makeDefault(method)}>
                          Use this one
                        </button>
                      )}
                      <button type="button" className="plain danger" onClick={() => setLeaving(method)}>
                        Remove
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section>
        <h2>Requests so far</h2>
        {payouts.data.length === 0 ? (
          <p>You have not asked for a payout yet.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Asked on</th>
                <th className="right">You get</th>
                <th>To</th>
                <th>State</th>
              </tr>
            </thead>
            <tbody>
              {payouts.data.map((payout) => (
                <tr key={payout.id}>
                  <td className="num">{date(payout.requested_at)}</td>
                  <td className="right num">
                    <b>{money(payout.amount_net_usd)}</b>
                  </td>
                  <td className="address">
                    {payout.method_name}, {payout.account_identifier}
                  </td>
                  <td className="address">
                    <span className={`tag ${STATUS[payout.status].tone}`}>{STATUS[payout.status].name}</span>{" "}
                    {payout.resolved_at && date(payout.resolved_at)}
                    {payout.reference && <small className="soft"> Reference: {payout.reference}</small>}
                    {payout.note && <small className="soft"> {payout.note}</small>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {open === "add" && <AddMethod done={methods.reload} close={() => setOpen(null)} />}
      {open === "request" && chosen && (
        <Confirm
          title="Ask for this payout?"
          button={`Ask for ${money(available - fee)}`}
          act={() => api("/earnings/payouts", { method: "POST" })}
          done={() => {
            summary.reload();
            payouts.reload();
          }}
          close={() => setOpen(null)}
        >
          <p>
            To your {chosen.method_name}: <b className="address">{chosen.account_identifier}</b>
          </p>
          <p>
            {money(available)} minus {money(fee)} fee. Look at the address once more, a payment to a wrong one cannot be taken back.
          </p>
        </Confirm>
      )}
      {leaving && (
        <Confirm
          title="Remove this payment method?"
          button="Remove it"
          danger
          act={() => api(`/earnings/payment-methods/${leaving.id}`, { method: "DELETE" })}
          done={methods.reload}
          close={() => setLeaving(null)}
        >
          <p className="address">
            {leaving.method_name}, {leaving.account_identifier}. Requests that are already waiting are still paid to it.
          </p>
        </Confirm>
      )}
    </>
  );
}
