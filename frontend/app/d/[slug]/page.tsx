import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";
import Frame from "@/components/Frame";
import { bytes } from "@/lib/format";
import { publicFacts, sharedFile } from "@/lib/server";
import Gate from "./Gate";
import Report from "./Report";

type Props = { params: Promise<{ slug: string }> };

const read = cache(sharedFile); // once for the metadata and the page

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const file = await read((await params).slug);
  if (!file) return { title: "File not found" };
  const description = `${bytes(file.size_bytes)}, shared by ${file.owner}. Delivered in Telegram.`;
  return {
    title: file.name,
    description,
    robots: { index: false, follow: false }, // Links are for the people who were given them
    openGraph: { title: file.name, description },
  };
}

export default async function SharedFilePage({ params }: Props) {
  const [file, facts] = await Promise.all([read((await params).slug), publicFacts()]);
  if (!file) notFound();
  return (
    <Frame>
      <Gate file={file} steps={facts?.gate_steps ?? 3} keptMinutes={facts?.delete_after_minutes ?? 10}>
        <Report slug={file.slug} />
      </Gate>
    </Frame>
  );
}
