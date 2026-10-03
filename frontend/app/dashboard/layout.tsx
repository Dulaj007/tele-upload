import type { Metadata } from "next";
import { redirect } from "next/navigation";
import Shell from "@/components/panel/Shell";
import { me } from "@/lib/server";

export const metadata: Metadata = { title: "Dashboard", robots: { index: false } };

const TABS = [
  { href: "/dashboard", name: "Files" },
  { href: "/dashboard/earnings", name: "Earnings" },
  { href: "/dashboard/payouts", name: "Payouts" },
  { href: "/dashboard/settings", name: "Settings" },
];

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const user = await me();
  if (!user) redirect("/login");
  return (
    <Shell who={user.handle} tabs={TABS} signOut={{ path: "/auth/logout", to: "/" }}>
      {children}
    </Shell>
  );
}
