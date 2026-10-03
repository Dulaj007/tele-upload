import { redirect } from "next/navigation";
import { me } from "@/lib/server";
import Files from "./Files";

export default async function FilesPage() {
  const user = await me();
  if (!user) redirect("/login");
  return <Files bot={user.upload_bot} />;
}
