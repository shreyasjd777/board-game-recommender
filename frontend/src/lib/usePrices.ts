"use client";

import { useEffect, useState } from "react";
import { getPrices, type PricesResponse } from "./api";

const POLL_MS = 5000;
const MAX_POLLS = 18; // about 90 seconds; retailers ask for slow, polite scraping

/**
 * Loads prices after the page has rendered. While the backend is still
 * fetching a retailer (`refreshing`), it asks again every few seconds.
 */
export function usePrices(bggId: number) {
  const [data, setData] = useState<PricesResponse | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let polls = 0;

    const load = async () => {
      try {
        const res = await getPrices(bggId);
        if (cancelled) return;
        setData(res);
        setError(false);
        if (res.refreshing && ++polls < MAX_POLLS) timer = setTimeout(load, POLL_MS);
      } catch {
        if (!cancelled) setError(true);
      }
    };
    load();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [bggId]);

  const best = data?.offers.find((o) => o.is_best) ?? null;
  const loading = !error && (!data || (data.refreshing && !best));
  return { data, best, loading, error };
}
