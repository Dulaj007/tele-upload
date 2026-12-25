import type { Metadata } from "next";
import Link from "next/link";
import Frame from "@/components/Frame";
import Login from "./Login";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <Frame>
      <div className="wrap page narrow">
        <h1>Sign in</h1>
        <Login />
        <div>
          <details>
            <summary>Forgot your password or your handle?</summary>
            <p>
              Send <b>/password</b> to the upload bot in Telegram. It answers with a link to a new password, and with your handle.
            </p>
          </details>
          <details>
            <summary>No account yet?</summary>
            <p>
              <Link href="/signup">Sign up</Link> with your Telegram account. It takes a minute.
            </p>
          </details>
        </div>
      </div>
    </Frame>
  );
}
