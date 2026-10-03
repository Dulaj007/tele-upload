"use client";

import { useState } from "react";
import Confirm from "@/components/panel/Confirm";
import { Trouble } from "@/components/panel/parts";
import { Field } from "@/components/ui";
import { api } from "@/lib/api";
import { feeText } from "@/lib/earnings";
import { country, date, money } from "@/lib/format";
import { useLoad } from "@/lib/hooks";

type Rate = { country_code: string; cpm_usd: string; updated_at: string };
type Method = { id: number; name: string; identifier_label: string; fee_flat_usd: string; fee_percent: string; min_payout_usd: string; is_active: boolean };
type Open = { rate: Rate | null } | { method: Method | null } | { remove: Rate } | null;

export default function RatesPage() {
  const rates = useLoad<Rate[]>("/admin/rates");
  const methods = useLoad<Method[]>("/admin/payout-methods");
  const [open, setOpen] = useState<Open>(null);
  const close = () => setOpen(null);
  const problem = rates.error ?? methods.error;
  if (problem) return <Trouble error={problem} retry={() => [rates, methods].forEach((part) => part.reload())} />;

  return (
    <>
      <h1>Rates</h1>
      <section>
        <div className="head">
          <div>
            <h2>For a thousand downloads</h2>
            <p className="soft">A change counts for downloads from now on. Money that is already earned keeps its amount.</p>
          </div>
          <button type="button" className="plain" onClick={() => setOpen({ rate: null })}>
            Add a country
          </button>
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Country</th>
              <th className="right">Rate</th>
              <th>Changed</th>
              <th>
                <span className="sr">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {rates.data?.map((rate) => (
              <tr key={rate.country_code}>
                <td>
                  <b>{country(rate.country_code)}</b>
                </td>
                <td className="right num">{money(rate.cpm_usd)}</td>
                <td className="num" data-name="Changed">
                  {date(rate.updated_at)}
                </td>
                <td>
                  <div className="actions">
                    <button type="button" className="plain" onClick={() => setOpen({ rate })} aria-label={`Change ${country(rate.country_code)}`}>
                      Change
                    </button>
                    {rate.country_code !== "*" && (
                      <button type="button" className="plain danger" onClick={() => setOpen({ remove: rate })} aria-label={`Remove ${country(rate.country_code)}`}>
                        Remove
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <div className="head">
          <h2>Ways to be paid</h2>
          <button type="button" className="plain" onClick={() => setOpen({ method: null })}>
            Add one
          </button>
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Users enter</th>
              <th>Fee</th>
              <th>Smallest payout</th>
              <th>
                <span className="sr">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {methods.data?.map((method) => (
              <tr key={method.id}>
                <td>
                  <b>{method.name}</b> {!method.is_active && <span className="tag">Off</span>}
                </td>
                <td data-name="Users enter:">{method.identifier_label}</td>
                <td className="num" data-name="Fee">
                  {feeText(method)}
                </td>
                <td className="num" data-name="From">
                  {money(method.min_payout_usd)}
                </td>
                <td>
                  <div className="actions">
                    <button type="button" className="plain" onClick={() => setOpen({ method })} aria-label={`Change ${method.name}`}>
                      Change
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {open && "rate" in open && <RateDialog rate={open.rate} done={rates.reload} close={close} />}
      {open && "method" in open && <MethodDialog method={open.method} done={methods.reload} close={close} />}
      {open && "remove" in open && (
        <Confirm title={`Remove ${country(open.remove.country_code)}?`} button="Remove the rate" danger act={() => api(`/admin/rates/${open.remove.country_code}`, { method: "DELETE" })} done={rates.reload} close={close}>
          <p>Downloads from there then get the rate for all other countries.</p>
        </Confirm>
      )}
    </>
  );
}

function RateDialog({ rate, done, close }: { rate: Rate | null; done: () => void; close: () => void }) {
  return (
    <Confirm
      title={rate ? country(rate.country_code) : "Add a country"}
      button="Save the rate"
      act={(form) => {
        const code = rate?.country_code ?? String(form.get("code")).toUpperCase();
        return api(`/admin/rates/${encodeURIComponent(code)}`, { method: "PUT", body: { cpm_usd: form.get("cpm") } });
      }}
      done={done}
      close={close}
    >
      {!rate && (
        <Field label="Country" hint="Two letters, for example LK or DE.">
          <input name="code" pattern="[A-Za-z]{2}" title="Two letters" maxLength={2} autoComplete="off" required />
        </Field>
      )}
      <Field label="Dollars for a thousand downloads">
        <input name="cpm" type="number" min={0} max={100000} step="0.0001" defaultValue={rate ? Number(rate.cpm_usd) : ""} required />
      </Field>
    </Confirm>
  );
}

function MethodDialog({ method, done, close }: { method: Method | null; done: () => void; close: () => void }) {
  return (
    <Confirm
      title={method ? method.name : "Add a way to be paid"}
      button="Save"
      act={(form) => {
        const body = { ...Object.fromEntries(form), is_active: form.has("is_active") };
        return api(method ? `/admin/payout-methods/${method.id}` : "/admin/payout-methods", { method: method ? "PUT" : "POST", body });
      }}
      done={done}
      close={close}
    >
      <Field label="Name">
        <input name="name" defaultValue={method?.name} maxLength={60} required />
      </Field>
      <Field label="What users enter" hint="For example “Wallet address”.">
        <input name="identifier_label" defaultValue={method?.identifier_label} maxLength={60} required />
      </Field>
      <Field label="Fee in dollars">
        <input name="fee_flat_usd" type="number" min={0} max={100000} step="0.0001" defaultValue={Number(method?.fee_flat_usd ?? 0)} required />
      </Field>
      <Field label="Fee in percent">
        <input name="fee_percent" type="number" min={0} max={99.9999} step="0.0001" defaultValue={Number(method?.fee_percent ?? 0)} required />
      </Field>
      <Field label="Smallest payout in dollars">
        <input name="min_payout_usd" type="number" min={0} max={100000} step="0.0001" defaultValue={Number(method?.min_payout_usd ?? 20)} required />
      </Field>
      <label className="check">
        <input type="checkbox" name="is_active" defaultChecked={method?.is_active ?? true} />
        <span>Offered to users</span>
      </label>
    </Confirm>
  );
}
