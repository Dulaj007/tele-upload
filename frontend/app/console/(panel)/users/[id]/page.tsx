import { notFound } from "next/navigation";
import User from "./User";

export default async function UserPage({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isSafeInteger(id)) notFound();
  return <User id={id} />;
}
