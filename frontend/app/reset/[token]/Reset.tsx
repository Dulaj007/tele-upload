"use client";

import { useRouter } from "next/navigation";
import NewPassword from "@/components/NewPassword";
import { Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { useLoad } from "@/lib/hooks";

export default function Reset({ token }: { token: string }) {
  const router = useRouter();
  const path = `/auth/reset/${encodeURIComponent(token)}`;
  const { data, error } = useLoad<{ handle: string }>(path);

  if (error) return <Notice kind="bad">{error.message} Send /password to the bot for a new one.</Notice>;
  if (!data) return <p className="soft">Checking the link…</p>;

  async function save(password: string) {
    await api(path, { body: { password } });
    router.push("/dashboard");
  }
  return (
    <>
      <p>
        For the account <b>{data.handle}</b>. All devices that are signed in now will be signed out.
      </p>
      <NewPassword handle={data.handle} button="Save and sign in" save={save} />
    </>
  );
}
