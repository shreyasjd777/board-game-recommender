"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import GameCard from "@/components/GameCard";
import { filtersToQuery, recommend, type RecommendResponse } from "@/lib/api";
import { moodLabel, PAGE_SIZE, parseFilters, skillLabel, timeLabel } from "@/lib/options";

function Results() {
  const params = useSearchParams();
  const filters = parseFilters(new URLSearchParams(params.toString()));
  const query = filters ? filtersToQuery(filters) : "";
  const [data, setData] = useState<RecommendResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [shown, setShown] = useState(PAGE_SIZE);

  useEffect(() => {
    const f = parseFilters(new URLSearchParams(query));
    if (!f) return;
    let cancelled = false;
    setData(null);
    setError(null);
    setShown(PAGE_SIZE);
    recommend(f)
      .then((res) => !cancelled && setData(res))
      .catch(() => !cancelled && setError("We couldn't reach the server. It may be waking up, so try again in a moment."));
    return () => {
      cancelled = true;
    };
  }, [query]);

  if (!filters) {
    return (
      <p>
        That search link is missing something.{" "}
        <Link href="/" className="text-accent underline">
          Start a new search
        </Link>
        .
      </p>
    );
  }

  const summary = `${filters.players} ${filters.players === 1 ? "player" : "players"} · ${moodLabel(filters.mood)} · ${timeLabel(filters.time)} · ${skillLabel(filters.skill)}`;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Your picks</h1>
          <p className="text-muted">{summary}</p>
        </div>
        <Link href="/" className="text-sm text-accent underline">
          Change answers
        </Link>
      </div>

      {error && <p className="rounded-xl border border-line bg-card p-4">{error}</p>}

      {!data && !error && (
        <ul className="space-y-3" aria-label="Loading results">
          {Array.from({ length: 3 }).map((_, i) => (
            <li key={i} className="h-36 animate-pulse rounded-2xl border border-line bg-card" />
          ))}
        </ul>
      )}

      {data && data.total === 0 && (
        <div className="rounded-xl border border-line bg-card p-4">
          <p className="font-medium">No games fit all four answers.</p>
          <p className="text-muted">Try a different time or skill level.</p>
        </div>
      )}

      {data && data.total > 0 && (
        <>
          <p className="text-sm text-muted">
            {data.total} {data.total === 1 ? "game fits" : "games fit"}. Showing the top {Math.min(shown, data.total)}.
          </p>
          <ol className="space-y-3">
            {data.results.slice(0, shown).map((rec, i) => (
              <GameCard key={rec.game.bgg_id} rec={rec} rank={i + 1} query={query} />
            ))}
          </ol>
          {shown < data.total && (
            <button
              type="button"
              onClick={() => setShown((s) => s + PAGE_SIZE)}
              className="w-full rounded-xl border border-line bg-card px-6 py-3 font-medium hover:border-muted"
            >
              Show more ({Math.min(PAGE_SIZE, data.total - shown)} of {data.total - shown} left)
            </button>
          )}
        </>
      )}
    </div>
  );
}

export default function ResultsPage() {
  return (
    <Suspense fallback={null}>
      <Results />
    </Suspense>
  );
}
