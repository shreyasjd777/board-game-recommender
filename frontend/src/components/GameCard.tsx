import Link from "next/link";
import type { Recommendation } from "@/lib/api";
import { formatPlayers, formatTime } from "@/lib/options";
import BestPrice from "./BestPrice";
import GameImage from "./GameImage";

export default function GameCard({ rec, rank, query }: { rec: Recommendation; rank: number; query: string }) {
  const g = rec.game;
  return (
    <li className="rounded-2xl border border-line bg-card p-4">
      <div className="flex gap-4">
        <GameImage name={g.name} src={g.image_url} />
        <div className="min-w-0 flex-1 space-y-1">
          <h2 className="text-lg font-semibold leading-tight">
            <span className="mr-2 text-muted">{rank}.</span>
            <Link href={`/games/${g.bgg_id}?${query}`} className="hover:underline">
              {g.name}
            </Link>
            {g.year && <span className="ml-2 text-sm font-normal text-muted">({g.year})</span>}
          </h2>
          <p className="text-sm text-muted">
            {formatPlayers(g.min_players, g.max_players)} · {formatTime(g.min_time, g.max_time)}
            {g.weight != null && <> · weight {g.weight.toFixed(1)}/5</>}
          </p>
          <p className="text-sm">{rec.reasons[0]}</p>
          <div className="pt-1">
            <BestPrice bggId={g.bgg_id} />
          </div>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm">
        <Link href={`/games/${g.bgg_id}?${query}`} className="font-medium text-accent hover:underline">
          Details and prices
        </Link>
        <a href={g.bgg_url} target="_blank" rel="noopener noreferrer" className="text-muted hover:underline">
          View on BGG ↗
        </a>
      </div>
    </li>
  );
}
