import type { Metadata } from "next";
import { publicFacts } from "@/lib/server";
import Earnings from "./Earnings";

export const metadata: Metadata = { title: "Earnings" };

export default async function EarningsPage() {
  const facts = await publicFacts();
  return <Earnings holdDays={facts?.hold_days ?? 3} repeatHours={facts?.repeat_hours ?? 24} />;
}
