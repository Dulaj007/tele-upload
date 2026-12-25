import type { Metadata } from "next";
import Frame from "@/components/Frame";
import Reset from "./Reset";

export const metadata: Metadata = { title: "New password", robots: { index: false }, referrer: "no-referrer" };

export default async function ResetPage({ params }: { params: Promise<{ token: string }> }) {
  return (
    <Frame>
      <div className="wrap page narrow">
        <h1>New password</h1>
        <Reset token={(await params).token} />
      </div>
    </Frame>
  );
}
