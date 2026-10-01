import Link from "next/link";
import { connection } from "next/server";
import type { CSSProperties } from "react";
import Calculator from "@/components/Calculator";
import Frame from "@/components/Frame";
import LockLoop from "@/components/LockLoop";
import { country, money } from "@/lib/format";
import { publicFacts } from "@/lib/server";

export default async function Home() {
  await connection(); // The rates come from the database, which does not exist yet during the build
  const facts = await publicFacts();
  const steps = facts?.gate_steps ?? 3;
  const seconds = steps * (facts?.gate_step_seconds ?? 10);
  const top = facts?.rates.slice(0, 8) ?? [];
  const highest = Number(top[0]?.cpm_usd ?? 1) || 1;

  return (
    <Frame>
      <section className="hero">
        <div className="wrap">
          <h1>Send a file. Earn when it arrives.</h1>
          <p>
            Give your file to a Telegram bot and share the link it answers with. Whoever opens the link waits {seconds} seconds, then
            Telegram brings them the file and the download is added to your balance.
          </p>
          <div className="actions">
            <Link href="/signup" className="beam">
              Sign up with Telegram
            </Link>
            <Link href="/how-it-works">How it works</Link>
          </div>
        </div>
        <LockLoop steps={steps} />
      </section>

      <section className="wrap block">
        <h2>From your chat to theirs</h2>
        <ol className="stages">
          <li>
            <h3>Hand it to the bot</h3>
            <p>Send any file up to 2 GB to the upload bot. It goes from your phone to Telegram, not to a server of ours.</p>
          </li>
          <li>
            <h3>Share the link</h3>
            <p>The bot answers with a link that you can post anywhere. The people who open it need no account here.</p>
          </li>
          <li>
            <h3>It arrives in Telegram</h3>
            <p>After the wait a second bot delivers the file into their chat. Only then does the download count for you.</p>
          </li>
        </ol>
      </section>

      {facts && top.length > 0 && (
        <section className="wrap block">
          <h2>What a thousand downloads bring</h2>
          <div className="pair">
            <ul className="gauge">
              {[...top, { country_code: "*", cpm_usd: facts.other_countries_usd }].map((rate) => (
                <li key={rate.country_code}>
                  <span>{country(rate.country_code)}</span>
                  <i style={{ "--part": Number(rate.cpm_usd) / highest } as CSSProperties}>{money(rate.cpm_usd)}</i>
                </li>
              ))}
            </ul>
            <Calculator rates={facts.rates} others={facts.other_countries_usd} />
          </div>
        </section>
      )}

      <section className="wrap block">
        <h2>Good to know</h2>
        <div>
          <details>
            <summary>Do the people I send files to need an account?</summary>
            <p>Not here. They need Telegram, because that is where the file is delivered.</p>
          </details>
          <details>
            <summary>Which downloads count?</summary>
            <p>
              Those that really arrived in somebody’s chat. Your own downloads and visits by scripts do not count, and the same person
              counts once per file in {facts?.repeat_hours ?? 24} hours.
            </p>
          </details>
          <details>
            <summary>When can I take the money out?</summary>
            <p>
              A download is held back for {facts?.hold_days ?? 3} days, then it belongs to your available balance.
              {facts?.min_payout_usd ? ` From ${money(facts.min_payout_usd)} on you can ask for a payout.` : " Then you can ask for a payout."}{" "}
              A person looks at every request, so it can take a few days.
              {facts && facts.payout_methods.length > 0 && ` Paid with ${new Intl.ListFormat("en", { type: "disjunction" }).format(facts.payout_methods)}.`}
            </p>
          </details>
          <details>
            <summary>How long does a file stay?</summary>
            <p>
              Until you delete it. The copy in the chat of the person who downloaded it disappears after {facts?.delete_after_minutes ?? 10}{" "}
              minutes, unless they save or forward it.
            </p>
          </details>
          <details>
            <summary>What may I upload?</summary>
            <p>
              What is yours, or what you have permission to share. Anyone can report a file, and files that break the{" "}
              <Link href="/terms">terms</Link> are removed.
            </p>
          </details>
        </div>
      </section>
    </Frame>
  );
}
