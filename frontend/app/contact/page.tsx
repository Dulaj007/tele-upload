import type { Metadata } from "next";
import Frame from "@/components/Frame";
import Contact from "./Contact";

export const metadata: Metadata = { title: "Contact" };

export default function ContactPage() {
  return (
    <Frame>
      <div className="wrap page narrow">
        <h1>Contact</h1>
        <p>A question, a payout that did not arrive, a file that should not be here: write to us. The answer comes by email.</p>
        <Contact />
      </div>
    </Frame>
  );
}
