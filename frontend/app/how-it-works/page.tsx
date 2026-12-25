import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import Frame from "@/components/Frame";
import Lock from "@/components/Lock";
import { publicFacts } from "@/lib/server";

export const metadata: Metadata = {
  title: "How it works",
  description: "What happens to a file between your chat and the chat of the person who downloads it.",
};

export default async function HowItWorks() {
  await connection();
  const facts = await publicFacts();
  const steps = facts?.gate_steps ?? 3;
  return (
    <Frame>
      <Lock steps={steps} at={Math.min(2, steps)} filling still />
      <article className="wrap page text">
        <h1>How it works</h1>
        <p>
          Tele Upload is a link in front of Telegram. We keep the name of your file, its size, and the place where Telegram stores it.
          The file itself never passes through our servers.
        </p>

        <h2>When you upload</h2>
        <p>
          You send the file to the upload bot. The bot puts a copy into a private channel and answers with a link. The same file sent
          twice gives the same link.
        </p>

        <h2>When somebody opens the link</h2>
        <p>
          The page raises them through {steps === 1 ? "one lock" : `${steps} locks`}, {facts?.gate_step_seconds ?? 10} seconds each. The
          server keeps the time, so going faster is not possible. The last gate opens a chat with the delivery bot, and the bot sends the
          file. After {facts?.delete_after_minutes ?? 10} minutes it takes the message back, so whoever wants to keep the file saves it.
        </p>

        <h2>What a download is worth</h2>
        <p>
          It counts when the file has arrived in the chat, not before. The country of the visitor decides the rate. These downloads stay
          in your history, but bring no money:
        </p>
        <ul>
          <li>your own,</li>
          <li>a second one of the same file by the same person within {facts?.repeat_hours ?? 24} hours,</li>
          <li>visits that look like a script and not like a person.</li>
        </ul>
        <p>
          New money is held back for {facts?.hold_days ?? 3} days. Then you can ask for a payout on your dashboard. A person checks the
          request and sends the money. If a payout is rejected, you see the reason.
        </p>

        <h2>When you delete a file</h2>
        <p>
          The link stops working at once. For seven days you can bring the file back, then it is deleted from the channel as well.
        </p>

        <h2>What this depends on</h2>
        <p>
          Telegram. If Telegram closes the channel or a bot, links can stop working, and we cannot prevent that. Keep the original of
          everything you upload.
        </p>
        <div className="actions">
          <Link href="/signup" className="beam">
            Sign up with Telegram
          </Link>
          <Link href="/contact">Ask a question</Link>
        </div>
      </article>
    </Frame>
  );
}
