"use client";

import Link from "next/link";
import { useState } from "react";
import Confirm from "@/components/panel/Confirm";
import { Choice, Copy, Pager, Trouble } from "@/components/panel/parts";
import { Field } from "@/components/ui";
import { api } from "@/lib/api";
import { date, dateTime, money, number } from "@/lib/format";
import { useList } from "@/lib/hooks";

type Payout = {
  id: number;
  user_id: number;
  handle: string;
  user_status: string;
  method_name: string;
  account_identifier: string;
  amount_gross_usd: string;
  fee_usd: string;
  amount_net_usd: string;
  requested_at: string;
  resolved_at: string | null;
  reference: string | null;
  note: string | null;
  downloads: number;
  people: number;
};
type Status = "pending" | "paid" | "rejected";

export default function PayoutQueue() {
  const [status, setStatus] = useState<Status>("pending");
  const [dialog, setDialog] = useState<{ kind: "paid" | "reject"; payout: Payout } | null>(null);
  const { rows, total, data, pager, error, reload } = useList<Payout>("/admin/payouts", { status });
  const close = () => setDialog(null);

  return (
    <>
      <div className="head">
        <h1>Payouts</h1>
        <Choice label="Show" value={status} options={{ pending: "Open", paid: "Paid", rejected: "Rejected" }} onChange={setStatus} />
      </div>
      {error && <Trouble error={error} retry={reload} />}
      {data && total === 0 && <p>{status === "pending" ? "Nobody is waiting for money." : "None yet."}</p>}
      <div className="cards">
        {rows.map((payout) => (
          <article key={payout.id} className="card">
            <div className="head">
              <div>
                <p className="big num">{money(payout.amount_net_usd)}</p>
                <p className="soft num">
                  {money(payout.amount_gross_usd)} minus {money(payout.fee_usd)} fee
                </p>
              </div>
              <div>
                <p>
                  <Link href={`/console/users/${payout.user_id}`}>{payout.handle}</Link>{" "}
                  {payout.user_status !== "active" && <span className="tag bad">Suspended</span>}
                </p>
                <p className="soft num">Asked on {dateTime(payout.requested_at)}</p>
              </div>
            </div>
            <p>
              {payout.method_name}: <b className="address">{payout.account_identifier}</b>
            </p>
            {payout.downloads > 0 && (
              <p className="num">
                For {number(payout.downloads)} downloads by {number(payout.people)} {payout.people === 1 ? "person" : "different people"}{" "}
                {payout.downloads / payout.people > 5 && <span className="tag bad">Few people, look closer</span>}
              </p>
            )}
            {status === "pending" ? (
              <div className="actions">
                <Copy text={payout.account_identifier}>Copy address</Copy>
                <button type="button" className="beam small" onClick={() => setDialog({ kind: "paid", payout })}>
                  Mark as paid
                </button>
                <button type="button" className="plain danger" onClick={() => setDialog({ kind: "reject", payout })}>
                  Reject
                </button>
              </div>
            ) : (
              <p className="soft">
                {payout.resolved_at && date(payout.resolved_at)}: {payout.reference ?? payout.note}
              </p>
            )}
          </article>
        ))}
      </div>
      <Pager {...pager} />

      {dialog?.kind === "paid" && (
        <Confirm
          title={`You sent ${money(dialog.payout.amount_net_usd)}?`}
          button="Mark as paid"
          act={(form) => api(`/admin/payouts/${dialog.payout.id}/paid`, { body: { reference: form.get("reference") } })}
          done={reload}
          close={close}
        >
          <p>This page sends no money. Mark the payout after the transfer, it cannot be undone.</p>
          <Field label="Reference of the transfer" hint={`For example the transaction hash. ${dialog.payout.handle} sees it.`}>
            <input name="reference" maxLength={200} autoComplete="off" spellCheck={false} required />
          </Field>
        </Confirm>
      )}
      {dialog?.kind === "reject" && (
        <Confirm
          title="Reject this payout?"
          button="Reject it"
          danger
          act={(form) => api(`/admin/payouts/${dialog.payout.id}/reject`, { body: { note: form.get("note"), void: form.has("void") } })}
          done={reload}
          close={close}
        >
          <Field label="Reason" hint={`${dialog.payout.handle} sees it.`}>
            <textarea name="note" rows={3} maxLength={500} required />
          </Field>
          <label className="check">
            <input type="checkbox" name="void" />
            <span>
              These downloads were not real. Take the money back for good. Without this it returns to the balance, for example after a wrong
              address.
            </span>
          </label>
        </Confirm>
      )}
    </>
  );
}
