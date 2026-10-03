"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError, messageOf } from "./api";

/** One thing at a time that a button starts: whether it runs, and what went wrong. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(work: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setError(null);
    try {
      await work();
      return true;
    } catch (problem) {
      setError(messageOf(problem));
      return false;
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run, setError };
}

type Loaded<T> = { path: string; data?: T; error?: ApiError };

/** Reads from the API. While a new page of a list loads, the old one stays visible. */
export function useLoad<T>(path: string) {
  const [state, setState] = useState<Loaded<T>>({ path: "" });
  const [round, setRound] = useState(0);

  useEffect(() => {
    const stop = new AbortController();
    api<T>(path, { signal: stop.signal }).then(
      (data) => setState({ path, data }),
      (error) => {
        if (!stop.signal.aborted) setState({ path, error: error as ApiError });
      },
    );
    return () => stop.abort();
  }, [path, round]);

  const reload = useCallback(() => setRound((n) => n + 1), []);
  return { data: state.data, error: state.error, loading: state.path !== path, reload };
}

/** Seconds left until a moment given in performance.now() time, `total` before the first look. */
export function useSecondsLeft(until: number, total: number): number {
  const [seen, setSeen] = useState({ until, left: total });
  useEffect(() => {
    const look = () => setSeen({ until, left: Math.max(0, Math.ceil((until - performance.now()) / 1000)) });
    const timer = setInterval(look, 200);
    return () => clearInterval(timer);
  }, [until]);
  return seen.until === until ? seen.left : total;
}

export type List<T> = { total: number; rows: T[] };

/** One page of a long list. A new search or filter starts at the first page again. */
export function useList<T>(path: string, filter: Record<string, string | number | boolean> = {}, size = 25) {
  const key = `${path}?${new URLSearchParams(Object.entries(filter).map(([name, value]) => [name, String(value)]))}`;
  const [place, setPlace] = useState({ key, page: 0 });
  const page = place.key === key ? place.page : 0;
  const list = useLoad<List<T>>(`${key}&limit=${size}&offset=${page * size}`);
  return {
    ...list,
    rows: list.data?.rows ?? [],
    total: list.data?.total ?? 0,
    pager: { page, pages: Math.ceil((list.data?.total ?? 0) / size), go: (to: number) => setPlace({ key, page: to }) },
  };
}
