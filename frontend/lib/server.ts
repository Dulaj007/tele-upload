import "server-only";

export type SharedFile = { slug: string; name: string; size_bytes: number; kind: string; owner: string };

const API = process.env.API_URL ?? "http://localhost:8000";

/** Calls the API from the server, for what a page or a link preview shows before any script runs. */
async function read<T>(path: string, revalidate: number): Promise<T | null> {
  const response = await fetch(`${API}${path}`, { next: { revalidate }, signal: AbortSignal.timeout(4000) });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`${path} answered ${response.status}`);
  return response.json();
}

export const sharedFile = (slug: string) => read<SharedFile>(`/public/files/${encodeURIComponent(slug)}`, 0);

export type Rate = { country_code: string; cpm_usd: string };
export type PublicFacts = {
  rates: Rate[];
  other_countries_usd: string;
  hold_days: number;
  repeat_hours: number;
  min_payout_usd: string | null;
  payout_methods: string[];
  delete_after_minutes: number;
  gate_steps: number;
  gate_step_seconds: number;
};

/** The numbers the public pages talk about. Null while the API is away, the pages work without. */
export const publicFacts = () => read<PublicFacts>("/public/facts", 300).catch(() => null);
