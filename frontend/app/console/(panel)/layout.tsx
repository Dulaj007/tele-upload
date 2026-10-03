import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Shell from "@/components/panel/Shell";
import { admin } from "@/lib/server";

export const metadata: Metadata = { title: "Admin", robots: { index: false, follow: false } };

const TABS = ["Overview", "Payouts", "Rates", "Files", "Users", "Reports", "Messages", "Log", "Settings"].map((name) => ({
  href: `/console/${name.toLowerCase()}`,
  name,
}));

export default async function ConsoleLayout({ children }: { children: React.ReactNode }) {
  const keeper = await admin();
  if (!keeper) notFound();
  return (
    <Shell who={keeper.username} tabs={TABS} signOut={{ path: "/admin/logout", to: "/" }}>
      {children}
    </Shell>
  );
}
