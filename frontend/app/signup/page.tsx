import type { Metadata } from "next";
import Link from "next/link";
import Frame from "@/components/Frame";
import Signup from "./Signup";

export const metadata: Metadata = { title: "Sign up" };

export default function SignupPage() {
  return (
    <Frame>
      <div className="wrap page narrow">
        <h1>Sign up</h1>
        <Signup />
        <p className="soft">
          You have an account already? <Link href="/login">Sign in</Link>
        </p>
      </div>
    </Frame>
  );
}
