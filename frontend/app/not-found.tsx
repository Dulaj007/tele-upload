import type { Metadata } from "next";
import Link from "next/link";
import Frame from "@/components/Frame";

export const metadata: Metadata = { title: "Not found" };

export default function NotFound() {
  return (
    <Frame>
      <div className="wrap page narrow">
        <h1>Nothing is moored here</h1>
        <p>The file was removed, or the link is not complete. Ask the person who gave it to you.</p>
        <p>
          <Link href="/">To the start page</Link>
        </p>
      </div>
    </Frame>
  );
}
