"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { Mark } from "@/components/Frame";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";

type Props = {
  who: string;
  tabs: { href: string; name: string }[];
  signOut: { path: string; to: string };
  children: ReactNode;
};

/** What the dashboard and the admin panel have in common. */
export default function Shell({ who, tabs, signOut, children }: Props) {
  const router = useRouter();
  const here = usePathname();
  const { busy, run } = useAction();

  async function leave() {
    if (await run(() => api(signOut.path, { method: "POST" }))) {
      router.push(signOut.to);
      router.refresh();
    }
  }

  return (
    <>
      <header className="top">
        <div className="wrap">
          <Link href="/" className="brand">
            <Mark />
            Tele Upload
          </Link>
          <span className="who">{who}</span>
          <button type="button" className="link" onClick={leave} disabled={busy}>
            Sign out
          </button>
        </div>
        <nav className="wrap tabs" aria-label="Sections">
          {tabs.map(({ href, name }) => (
            <Link key={href} href={href} aria-current={here === href || (href.split("/").length > 2 && here.startsWith(`${href}/`)) ? "page" : undefined}>
              {name}
            </Link>
          ))}
        </nav>
      </header>
      <main className="wrap panel">{children}</main>
    </>
  );
}
