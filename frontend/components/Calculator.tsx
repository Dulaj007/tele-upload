"use client";

import { useState } from "react";
import { country, money, number } from "@/lib/format";
import type { Rate } from "@/lib/server";
import { Field } from "./ui";

export default function Calculator({ rates, others }: { rates: Rate[]; others: string }) {
  const all = [...rates, { country_code: "*", cpm_usd: others }];
  const [code, setCode] = useState(all[0]!.country_code);
  const [downloads, setDownloads] = useState(5000);
  const rate = all.find((r) => r.country_code === code) ?? all[0]!;

  return (
    <div className="sum">
      <Field label="Downloads from">
        <select value={code} onChange={(e) => setCode(e.target.value)}>
          {all.map((r) => (
            <option key={r.country_code} value={r.country_code}>
              {country(r.country_code)}
            </option>
          ))}
        </select>
      </Field>
      <Field label={`${number(downloads)} downloads`}>
        <input type="range" min={500} max={50000} step={500} value={downloads} onChange={(e) => setDownloads(Number(e.target.value))} />
      </Field>
      <div>
        <output>{money((downloads * Number(rate.cpm_usd)) / 1000)}</output>
        <p>
          <small>at {money(rate.cpm_usd)} for a thousand, before the fee of the payout. Rates can change.</small>
        </p>
      </div>
    </div>
  );
}
