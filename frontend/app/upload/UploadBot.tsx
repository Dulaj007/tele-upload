"use client";

import Link from "next/link";
import { useLoad } from "@/lib/hooks";

export default function UploadBot() {
  const { data, error } = useLoad<{ upload_bot: string }>("/files/me");
  if (error) {
    return (
      <div className="actions">
        <Link href="/login" className="beam">
          Sign in first
        </Link>
        <Link href="/signup">Sign up</Link>
      </div>
    );
  }
  return (
    <div>
      <a className="beam" href={data ? `https://t.me/${data.upload_bot}` : undefined} target="_blank" rel="noreferrer">
        Open the bot
      </a>
    </div>
  );
}
