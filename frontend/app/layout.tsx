import type { Metadata, Viewport } from "next";
import { Sofia_Sans, Sofia_Sans_Extra_Condensed } from "next/font/google";
import "./globals.css";

const text = Sofia_Sans({ subsets: ["latin", "latin-ext"], variable: "--font-text" });
const head = Sofia_Sans_Extra_Condensed({ subsets: ["latin", "latin-ext"], variable: "--font-head" });

export const metadata: Metadata = {
  metadataBase: new URL(process.env.SITE_URL ?? "http://localhost:3000"),
  title: { default: "Tele Upload: share files through Telegram", template: "%s · Tele Upload" },
  description: "Give a file to a Telegram bot, share the link, and earn a little with every download that arrives.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#eef4f2" },
    { media: "(prefers-color-scheme: dark)", color: "#0a1a1e" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${text.variable} ${head.variable}`}>
      <body>{children}</body>
    </html>
  );
}
