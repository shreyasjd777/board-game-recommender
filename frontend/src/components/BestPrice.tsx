"use client";

import { formatPrice } from "@/lib/options";
import { usePrices } from "@/lib/usePrices";

/** The cheapest in-stock price for a card, loaded after the card appears. */
export default function BestPrice({ bggId }: { bggId: number }) {
  const { data, best, loading, error } = usePrices(bggId);

  if (loading) {
    return <span className="inline-block h-5 w-28 animate-pulse rounded bg-line" aria-label="Loading price" />;
  }
  if (error || !best) {
    const unchecked = error || (data?.offers.every((o) => o.status !== "ok" && o.status !== "not_found") ?? true);
    return (
      <span className="text-sm text-muted">
        {unchecked ? "Prices unavailable" : "No price found"}
        {data && (
          <>
            {" · "}
            <a href={data.amazon_url} target="_blank" rel="noopener noreferrer" className="underline">
              Search Amazon
            </a>
          </>
        )}
      </span>
    );
  }
  return (
    <span className="flex flex-wrap items-center gap-2 text-sm">
      <span className="text-base font-semibold">{formatPrice(best.price)}</span>
      <span className="text-muted">at {best.retailer_label}</span>
      {best.is_deal && (
        <span className="rounded-full bg-deal-soft px-2 py-0.5 text-xs font-semibold text-deal">Deal</span>
      )}
    </span>
  );
}
