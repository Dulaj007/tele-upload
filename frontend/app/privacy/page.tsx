import type { Metadata } from "next";
import Link from "next/link";
import Draft from "@/components/Draft";
import Frame from "@/components/Frame";

export const metadata: Metadata = { title: "Privacy" };

export default function Privacy() {
  return (
    <Frame>
      <article className="wrap page text">
        <h1>Privacy</h1>
        <Draft />
        <p>It does describe exactly what the software does.</p>

        <h2>If you upload files</h2>
        <ul>
          <li>Your Telegram ID and username, from the moment you sign up.</li>
          <li>Your password as a hash, from which it cannot be read.</li>
          <li>Names, sizes, types and times of your files, and how often each one was downloaded.</li>
          <li>The payment details you enter, and your payouts.</li>
        </ul>

        <h2>If you download a file</h2>
        <ul>
          <li>Your Telegram ID, the time, and which file it was.</li>
          <li>The country your address belongs to, because it decides the rate.</li>
          <li>Your IP address and browser name, to find scripts. Both are deleted after 30 days.</li>
          <li>A cookie with a random number, so that repeated downloads count once. It lasts one year.</li>
        </ul>

        <h2>What we never have</h2>
        <p>
          The contents of files. They are stored by Telegram, under{" "}
          <a href="https://telegram.org/privacy" rel="noreferrer">
            its own privacy policy
          </a>
          .
        </p>

        <h2>Cookies</h2>
        <p>One for signing in, and the one mentioned above. No advertising, no analytics, no fonts or scripts from other sites.</p>

        <h2>Deleting</h2>
        <p>
          A file you delete is gone for others at once, and leaves the channel after seven days. To delete your account, write to us with
          the <Link href="/contact">contact form</Link>.
        </p>
      </article>
    </Frame>
  );
}
