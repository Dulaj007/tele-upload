"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import NewPassword from "@/components/NewPassword";
import Qr from "@/components/Qr";
import { Field, Notice } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAction } from "@/lib/hooks";

type Start = { deep_link: string; nonce: string };
type Status = { state: "pending" | "linked" | "verified" | "consumed" | "burned" | "expired"; handle: string | null };

const KEPT = "signup"; // A phone may throw the page away while Telegram is open
const STAGES = ["Open the bot", "Enter the code", "Choose a password"];

export default function Signup() {
  const router = useRouter();
  const [start, setStart] = useState<Start | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const { busy, error, run, setError } = useAction();
  const nonce = start?.nonce;
  const state = status?.state ?? "pending";

  // Go on where the page was left
  useEffect(() => {
    const kept: Start | null = JSON.parse(sessionStorage.getItem(KEPT) ?? "null");
    if (!kept) return;
    api<Status>(`/auth/signup/${kept.nonce}`).then(
      (now) => {
        if (["pending", "linked", "verified"].includes(now.state)) {
          setStart(kept);
          setStatus(now);
        }
      },
      () => sessionStorage.removeItem(KEPT),
    );
  }, []);

  // The bot tells the server when the link was opened, the page has to ask
  useEffect(() => {
    if (!nonce || state !== "pending") return;
    const timer = setInterval(() => {
      api<Status>(`/auth/signup/${nonce}`).then(setStatus, () => undefined);
    }, 2000);
    return () => clearInterval(timer);
  }, [nonce, state]);

  const begin = () =>
    run(async () => {
      const fresh = await api<Start>("/auth/signup/start", { method: "POST" });
      sessionStorage.setItem(KEPT, JSON.stringify(fresh));
      setStatus(null);
      setStart(fresh);
    });

  function sendCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const code = String(new FormData(event.currentTarget).get("code"));
    void run(async () => {
      try {
        setStatus(await api<Status>(`/auth/signup/${nonce}/code`, { body: { code } }));
      } catch (problem) {
        // Too many wrong codes, or too late: only a new start helps
        if (problem instanceof ApiError && [404, 429].includes(problem.status)) setStart(null);
        throw problem;
      }
    });
  }

  async function finish(password: string) {
    await api(`/auth/signup/${nonce}/password`, { body: { password } });
    sessionStorage.removeItem(KEPT);
    router.push("/dashboard");
  }

  const over = state === "expired" || state === "burned";
  const stage = !start || over ? -1 : state === "pending" ? 0 : state === "linked" ? 1 : 2;

  return (
    <>
      <ol className="trail">
        {STAGES.map((name, i) => (
          <li key={name} data-done={i < stage} aria-current={i === stage ? "step" : undefined}>
            {name}
          </li>
        ))}
      </ol>

      {stage === -1 && (
        <div className="form">
          <p>Your account belongs to your Telegram account. We need no email address and no phone number.</p>
          {over && <Notice kind="bad">That took too long. Start again.</Notice>}
          {error && <Notice kind="bad">{error}</Notice>}
          <div>
            <button type="button" className="beam" onClick={begin} disabled={busy}>
              Start
            </button>
          </div>
          <p className="soft">
            By going on you accept the <Link href="/terms">terms</Link> and the <Link href="/privacy">privacy policy</Link>.
          </p>
        </div>
      )}

      {stage === 0 && start && (
        <div className="handoff">
          <div className="form">
            <p>
              Open the bot and press <b>Start</b>. It sends you a code with six digits.
            </p>
            <div>
              <a className="beam" href={start.deep_link} target="_blank" rel="noreferrer">
                Open Telegram
              </a>
            </div>
            <p className="soft" role="status">
              Waiting for Telegram. This page goes on by itself.
            </p>
          </div>
          <Qr text={start.deep_link} label="The same link as a QR code, for Telegram on your phone" />
        </div>
      )}

      {stage === 1 && (
        <form className="form" onSubmit={sendCode}>
          <Field label="Code from the bot" hint="It is good for five tries.">
            <input
              name="code"
              className="code"
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              title="Six digits"
              maxLength={6}
              required
              autoFocus
              onChange={() => setError(null)}
            />
          </Field>
          {error && <Notice kind="bad">{error}</Notice>}
          <div>
            <button className="beam" disabled={busy}>
              {busy ? "Checking…" : "Go on"}
            </button>
          </div>
        </form>
      )}

      {stage === 2 && (
        <>
          <p>
            Your handle will be <b>{status?.handle}</b>. You sign in with it, and people see it next to your files.
          </p>
          <NewPassword handle={status?.handle ?? ""} button="Create account" save={finish} />
        </>
      )}
    </>
  );
}
