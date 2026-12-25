export type Summary = {
  available_usd: string;
  held_usd: string;
  requested_usd: string;
  paid_usd: string;
  lifetime_usd: string;
  downloads_total: number;
  downloads_payable: number;
};

export type Method = {
  id: number;
  method_name: string;
  identifier_label: string;
  account_identifier: string;
  is_default: boolean;
  is_active: boolean;
  fee_flat_usd: string;
  fee_percent: string;
  min_payout_usd: string;
};

type Fees = { fee_flat_usd: string; fee_percent: string };

/** "$1.00 + 2 %", or "none" */
export function feeText({ fee_flat_usd, fee_percent }: Fees): string {
  const parts = [];
  if (Number(fee_flat_usd)) parts.push(`$${Number(fee_flat_usd).toFixed(2)}`);
  if (Number(fee_percent)) parts.push(`${Number(fee_percent)} %`);
  return parts.join(" + ") || "none";
}

/** Only to show it before the request. The server calculates the real one. */
export const feeOf = (amount: number, fees: Fees) => Number(fees.fee_flat_usd) + (amount * Number(fees.fee_percent)) / 100;
