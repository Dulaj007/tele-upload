export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

type Options = { method?: "GET" | "POST" | "PUT" | "DELETE"; body?: unknown; signal?: AbortSignal };

/** Calls the API from the browser. Errors carry a text that can be shown as it is. */
export async function api<T = unknown>(path: string, { method, body, signal }: Options = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: method ?? (body === undefined ? "GET" : "POST"),
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(0, "No connection. Check your network and try again.");
  }
  const answer = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, reason(response.status, answer?.detail));
  return answer as T;
}

function reason(status: number, detail: unknown): string {
  if (typeof detail === "string") return detail;
  // A field that was refused: [{ loc: ["body", "name"], msg: "..." }]
  if (Array.isArray(detail) && typeof detail[0]?.msg === "string") {
    return `${String(detail[0].loc?.at(-1) ?? "Entry").replaceAll("_", " ")}: ${detail[0].msg}`;
  }
  return status >= 500 ? "The server has a problem. Try again in a moment." : "That did not work.";
}

export function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : "That did not work. Try again.";
}
