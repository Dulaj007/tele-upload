import type { Metadata } from "next";
import { notFound } from "next/navigation";
import AdminLogin from "./AdminLogin";

export const metadata: Metadata = { title: "Sign in", robots: { index: false, follow: false }, referrer: "no-referrer" };

/*
  The address of the admin login is a secret of the web server (ADMIN_PATH_TOKEN, never with
  NEXT_PUBLIC_ in front, or it would be part of the scripts). A wrong one looks like any page
  that does not exist. That only keeps the login out of sight. What protects the panel are
  the password and the session, which the API checks on every request.
*/
export default async function AdminLoginPage({ params }: { params: Promise<{ token: string }> }) {
  const secret = process.env.ADMIN_PATH_TOKEN;
  if (!secret || (await params).token !== secret) notFound();
  return (
    <main className="wrap page narrow">
      <h1>Lock keeper</h1>
      <AdminLogin />
    </main>
  );
}
