"use client";

import { useState } from "react";
import Confirm from "@/components/panel/Confirm";
import { Field, Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { feeText } from "@/lib/earnings";
import { money } from "@/lib/format";
import { useLoad } from "@/lib/hooks";

type Option = { id: number; name: string; identifier_label: string; fee_flat_usd: string; fee_percent: string; min_payout_usd: string };

export default function AddMethod({ done, close }: { done: () => void; close: () => void }) {
  const { data, error } = useLoad<Option[]>("/earnings/payout-methods");
  const [chosen, setChosen] = useState<number | null>(null);
  const option = data?.find((one) => one.id === chosen) ?? data?.[0];

  return (
    <Confirm
      title="Where should the money go?"
      button="Save"
      act={(form) => api("/earnings/payment-methods", { body: { method_type_id: option?.id, account_identifier: form.get("account") } })}
      done={done}
      close={close}
    >
      {error && <Notice kind="bad">{error.message}</Notice>}
      {data?.length === 0 && <Notice>There is no payment method at the moment. Please try again later.</Notice>}
      {option && (
        <>
          <Field label="Method" hint={`Fee: ${feeText(option)}. Paid from ${money(option.min_payout_usd)} on.`}>
            <select value={option.id} onChange={(e) => setChosen(Number(e.target.value))}>
              {data!.map((one) => (
                <option key={one.id} value={one.id}>
                  {one.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label={option.identifier_label}>
            <input name="account" minLength={4} maxLength={128} autoComplete="off" spellCheck={false} required />
          </Field>
        </>
      )}
    </Confirm>
  );
}
