import Link from "next/link";

export function Mark() {
  return (
    <svg viewBox="0 0 30 26" fill="none" aria-hidden="true">
      <path d="M4 25V3M26 25V3M1 3h28" stroke="currentColor" strokeWidth="3.4" />
      <path d="M9.5 6.5h11v8h-11z" fill="#ff6a3a" />
      <path d="M7 21q2.7-2.6 5.3 0t5.4 0 5.3 0" stroke="var(--water)" strokeWidth="2.6" />
    </svg>
  );
}

/** Header and footer of the public pages. */
export default function Frame({ children }: { children: React.ReactNode }) {
  return (
    <>
      <header className="top">
        <div className="wrap">
          <Link href="/" className="brand">
            <Mark />
            Tele Upload
          </Link>
          <nav aria-label="Main">
            <Link href="/how-it-works" className="optional">
              How it works
            </Link>
            <Link href="/dashboard">Your files</Link>
            <Link href="/signup" className="beam small">
              Sign up
            </Link>
          </nav>
        </div>
      </header>
      <main>{children}</main>
      <footer className="bottom">
        <div className="wrap">
          <p>Tele Upload stores nothing itself. Files live on Telegram.</p>
          <Link href="/how-it-works">How it works</Link>
          <Link href="/terms">Terms</Link>
          <Link href="/privacy">Privacy</Link>
          <Link href="/contact">Contact</Link>
        </div>
      </footer>
    </>
  );
}
