import { useEffect, useState } from "react";

export type Source = "CTR" | "EFT" | "IFT";
export type Period = "30d" | "90d" | "all";
export type Filters = { period: Period; source: "ALL" | Source };

export async function getJSON<T>(path: string): Promise<T> {
  const r = await fetch(path, { headers: { Accept: "application/json" } });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json() as Promise<T>;
}

/** Fetch JSON and refetch when the URL changes. Keeps the last good data while loading. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (!path) return;
    let live = true;
    setLoading(true);
    setError(null);
    getJSON<T>(path)
      .then((d) => live && setData(d))
      .catch((e: Error) => live && setError(e.message))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [path]);
  return { data, error, loading };
}

export const qs = (o: Record<string, string | number | undefined>) =>
  "?" + Object.entries(o).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join("&");

export type ReportRow = {
  id: string; code: string; source: Source; frequency: string; period: string; period_start: string; period_end: string;
  seq: number; generated_on: string; status: string; status_label: string; status_on: string; txns: number; customers: number;
  total_mzn: number; reason: string | null; replaces: string | null; follow_up: boolean;
};
