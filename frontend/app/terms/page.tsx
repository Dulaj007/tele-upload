import type { Metadata } from "next";
import Link from "next/link";
import Draft from "@/components/Draft";
import Frame from "@/components/Frame";

export const metadata: Metadata = { title: "Terms" };

export default function Terms() {
  return (
    <Frame>
      <article className="wrap page text">
        <h1>Terms</h1>
        <Draft />
        <h2>Your account</h2>
        <p>
          An account belongs to one Telegram account. Your handle comes from your Telegram name and cannot be changed. You are responsible
          for what happens through your account, so keep the password to yourself.
        </p>
        <h2>What you may upload</h2>
        <p>Only files that are yours, or that you have permission to share. Never:</p>
        <ul>
          <li>works of others without their permission,</li>
          <li>intimate pictures without the consent of everybody in them,</li>
          <li>anything sexual that involves minors,</li>
          <li>malware,</li>
          <li>anything that is illegal where you or the people who download it live.</li>
        </ul>
        <h2>Removal</h2>
        <p>
          Files that break these rules are removed and accounts can be suspended, also after a report. Every download page has a form for
          reports. Owners of rights can also use the <Link href="/contact">contact form</Link>.
        </p>
        <h2>Earnings</h2>
        <p>
          Rates and fees can change for future downloads. Money that is already in your balance keeps its amount. A payout can be rejected
          when the downloads behind it were not made by real people.
        </p>
        <h2>Availability</h2>
        <p>
          Files are stored on Telegram, a service we do not control. It can stop working without warning, and there is no guarantee that a
          file stays available. Keep your own copy.
        </p>
        <h2>For the operator</h2>
        <p>
          Still missing here: who runs the service and where, an address for complaints about copyright, the law that applies, and rules
          for minors.
        </p>
      </article>
    </Frame>
  );
}
