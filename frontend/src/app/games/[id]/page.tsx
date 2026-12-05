"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import GameImage from "@/components/GameImage";
import { getGame, type GameDetail, type Offer } from "@/lib/api";
import { formatPlayers, formatPrice, formatTime, parseFilters } from "@/lib/options";
import { usePrices } from "@/lib/usePrices";

function offerNote(o: Offer): string {
  switch (o.status) {
    case "pending":
      return "Checking…";
    case "not_found":
      return "Not found at this store";
    case "blocked":
    case "error":
      return "Couldn't check this store right now";
    case "disabled":
      return "Price checks are off";
    default:
      return o.in_stock === false ? "Out of stock" : "";
  }
}

function PriceTable({ bggId }: { bggId: number }) {
  const { data, error } = usePrices(bggId);
  if (error) return <p className="text-muted">Prices are unavailable right now.</p>;
  if (!data) return <div className="h-24 animate-pulse rounded-xl bg-line" aria-label="Loading prices" />;

  return (
    <div className="space-y-3">
      <ul className="divide-y divide-line rounded-xl border border-line bg-card">
        {data.offers.map((o) => (
          <li key={o.retailer} className="flex flex-wrap items-center justify-between gap-3 p-4">
            <div>
              <p className="font-medium">
                {o.retailer_label}
                {o.is_best && <span className="ml-2 text-xs font-semibold text-accent">Cheapest</span>}
              </p>
              <p className="text-sm text-muted">{offerNote(o)}</p>
            </div>
            {o.status === "ok" && o.price != null && o.url ? (
              <div className="flex items-center gap-3">
                {o.is_deal && (
                  <span className="rounded-full bg-deal-soft px-2 py-0.5 text-xs font-semibold text-deal">Deal</span>
                )}
                <span className="text-right">
                  <span className="block font-semibold">{formatPrice(o.price)}</span>
                  {o.regular_price && (
                    <span className="block text-xs text-muted line-through">{formatPrice(o.regular_price)}</span>
                  )}
                </span>
                <a
                  href={o.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="rounded-lg bg-accent px-3 py-2 text-sm font-semibold text-white"
                >
                  Buy ↗
                </a>
              </div>
            ) : o.status === "pending" ? (
              <span className="inline-block h-5 w-16 animate-pulse rounded bg-line" />
            ) : null}
          </li>
        ))}
        <li className="flex flex-wrap items-center justify-between gap-3 p-4">
          <div>
            <p className="font-medium">Amazon</p>
            <p className="text-sm text-muted">We don&apos;t show Amazon prices</p>
          </div>
          <a
            href={data.amazon_url}
            target="_blank"
            rel="noopener noreferrer"
            className="rounded-lg border border-line px-3 py-2 text-sm font-semibold"
          >
            Search on Amazon ↗
          </a>
        </li>
      </ul>
      {data.refreshing && <p className="text-sm text-muted">Checking stores. This can take up to a minute.</p>}
    </div>
  );
}

function GamePage() {
  const { id } = useParams<{ id: string }>();
  const search = useSearchParams();
  const bggId = Number(id);
  const filters = parseFilters(new URLSearchParams(search.toString()));
  const filterKey = filters ? search.toString() : "";
  const [game, setGame] = useState<GameDetail | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getGame(bggId, parseFilters(new URLSearchParams(filterKey)))
      .then((g) => !cancelled && setGame(g))
      .catch(() => !cancelled && setError(true));
    return () => {
      cancelled = true;
    };
  }, [bggId, filterKey]);

  if (error) {
    return (
      <p>
        We couldn&apos;t load this game.{" "}
        <Link href="/" className="text-accent underline">
          Start a new search
        </Link>
        .
      </p>
    );
  }
  if (!game) return <div className="h-64 animate-pulse rounded-2xl bg-card" aria-label="Loading game" />;

  return (
    <article className="space-y-8">
      {filters && (
        <Link href={`/results?${filterKey}`} className="text-sm text-accent underline">
          ← Back to results
        </Link>
      )}
      <header className="flex flex-col gap-6 sm:flex-row">
        <GameImage name={game.name} src={game.image_url} size="lg" />
        <div className="space-y-2">
          <h1 className="text-3xl font-bold tracking-tight">
            {game.name}
            {game.year && <span className="ml-2 text-lg font-normal text-muted">({game.year})</span>}
          </h1>
          <p className="text-muted">
            {formatPlayers(game.min_players, game.max_players)} · {formatTime(game.min_time, game.max_time)}
            {game.weight != null && <> · weight {game.weight.toFixed(1)}/5</>}
          </p>
          {game.best_players.length > 0 && (
            <p className="text-sm">Best with {game.best_players.join(" or ")} players</p>
          )}
          {game.bayes_rating != null && (
            <p className="text-sm">
              BGG rating {game.avg_rating?.toFixed(1)}
              {game.bgg_rank && <> · rank #{game.bgg_rank}</>}
            </p>
          )}
          <a
            href={game.bgg_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-block pt-1 font-medium text-accent hover:underline"
          >
            View on BGG ↗
          </a>
        </div>
      </header>

      {game.match && (
        <section className="rounded-2xl border border-line bg-accent-soft p-4">
          <h2 className="mb-2 font-semibold">Why it matched</h2>
          <ul className="list-inside list-disc space-y-1 text-sm">
            {game.match.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </section>
      )}

      <section className="space-y-3">
        <h2 className="text-xl font-semibold">Prices</h2>
        <PriceTable bggId={game.bgg_id} />
      </section>

      {game.description && (
        <section className="space-y-2">
          <h2 className="text-xl font-semibold">About</h2>
          <p className="leading-relaxed">{game.description}</p>
        </section>
      )}

      {(game.mechanics.length > 0 || game.categories.length > 0) && (
        <section className="space-y-2">
          <h2 className="text-xl font-semibold">Mechanics and categories</h2>
          <ul className="flex flex-wrap gap-2 text-sm">
            {[...game.categories, ...game.mechanics].map((t) => (
              <li key={t} className="rounded-full border border-line px-3 py-1">
                {t}
              </li>
            ))}
          </ul>
        </section>
      )}
    </article>
  );
}

export default function Page() {
  return (
    <Suspense fallback={null}>
      <GamePage />
    </Suspense>
  );
}
