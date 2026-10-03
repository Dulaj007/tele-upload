import { notFound } from "next/navigation";
import PasswordForm from "@/components/panel/PasswordForm";
import { admin } from "@/lib/server";

export default async function AdminSettings() {
  const keeper = await admin();
  if (!keeper) notFound();
  return (
    <>
      <h1>Settings</h1>
      <section className="slim">
        <h2>Password of {keeper.username}</h2>
        <PasswordForm path="/admin/password" handle={keeper.username} minLength={12} />
      </section>
    </>
  );
}
