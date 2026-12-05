// Types and fetch helpers for the FastAPI backend.

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export type MoodKey = "chill" | "competitive" | "party" | "strategic" | "coop";
export type TimeKey = "under_30" | "30_60" | "60_120" | "120_plus";
export type SkillKey = "beginner" | "intermediate" | "experienced";

export interface SearchFilters {
  players: number;
  mood: MoodKey;
  time: TimeKey;
  skill: SkillKey;
}

export interface GameSummary {
  bgg_id: number;
  name: string;
  year: number | null;
  min_players: number;
  max_players: number;
  best_players: number[];
  min_time: number | null;
  max_time: number | null;
  weight: number | null;
  bayes_rating: number | null;
  avg_rating: number | null;
  bgg_rank: number | null;
  image_url: string | null;
  bgg_url: string;
}

export interface Recommendation {
  game: GameSummary;
  score: number;
  mood_score: number;
  reasons: string[];
}

export interface RecommendResponse {
  total: number;
  page_size: number;
  results: Recommendation[];
}

export interface GameDetail extends GameSummary {
  description: string | null;
  mechanics: string[];
  categories: string[];
  num_ratings: number;
  amazon_url: string;
  match: Recommendation | null;
}

export type OfferStatus = "ok" | "pending" | "not_found" | "blocked" | "error" | "disabled";

export interface Offer {
  retailer: string;
  retailer_label: string;
  status: OfferStatus;
  price: number | null;
  regular_price: number | null;
  in_stock: boolean | null;
  url: string | null;
  fetched_at: string | null;
  is_deal: boolean;
  is_best: boolean;
}

export interface PricesResponse {
  bgg_id: number;
  offers: Offer[];
  refreshing: boolean;
  amazon_url: string;
  bgg_url: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    throw new Error(`${res.status} ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export function recommend(filters: SearchFilters): Promise<RecommendResponse> {
  return request("/recommend", { method: "POST", body: JSON.stringify(filters) });
}

export function getGame(id: number, filters?: SearchFilters | null): Promise<GameDetail> {
  const qs = filters ? `?${filtersToQuery(filters)}` : "";
  return request(`/games/${id}${qs}`);
}

export function getPrices(id: number): Promise<PricesResponse> {
  return request(`/games/${id}/prices`);
}

export function filtersToQuery(f: SearchFilters): string {
  return new URLSearchParams({
    players: String(f.players),
    mood: f.mood,
    time: f.time,
    skill: f.skill,
  }).toString();
}
