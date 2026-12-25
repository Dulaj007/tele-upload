import type { Metadata } from "next";
import { redirect } from "next/navigation";
import PasswordForm from "@/components/panel/PasswordForm";
import { me } from "@/lib/server";

export const metadata: Metadata = { title: "Settings" };

export default async function SettingsPage() {
  const user = await me();
  if (!user) redirect("/login");
  return (
    <>
      <h1>Settings</h1>
      <p>
        You are <b>{user.handle}</b>
        {user.telegram_username ? `, connected with @${user.telegram_username} in Telegram.` : ", connected with your Telegram account."} The
        handle cannot be changed.
      </p>
      <section className="slim">
        <h2>Password</h2>
        <PasswordForm path="/auth/password" handle={user.handle} minLength={10} />
      </section>
    </>
  );
}
