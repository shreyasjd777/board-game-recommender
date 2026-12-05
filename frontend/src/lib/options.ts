// Form choices. Keys must match backend/recommender/config.py.

import type { MoodKey, SearchFilters, SkillKey, TimeKey } from "./api";

export const PLAYER_MIN = 1;
export const PLAYER_MAX = 12;
export const PAGE_SIZE = 5;

export const MOODS: { key: MoodKey; label: string; blurb: string; emoji: string }[] = [
  { key: "chill", label: "Chill", blurb: "Relaxed, low-conflict games", emoji: "🌿" },
  { key: "competitive", label: "Competitive", blurb: "Head-to-head, cut-throat play", emoji: "⚔️" },
  { key: "party", label: "Party", blurb: "Big groups, laughs and table talk", emoji: "🎉" },
  { key: "strategic", label: "Strategic", blurb: "Deep decisions and long-term plans", emoji: "♟️" },
  { key: "coop", label: "Co-op", blurb: "Win or lose together", emoji: "🤝" },
];

export const TIMES: { key: TimeKey; label: string }[] = [
  { key: "under_30", label: "Under 30 min" },
  { key: "30_60", label: "30 to 60 min" },
  { key: "60_120", label: "1 to 2 hours" },
  { key: "120_plus", label: "2 hours or more" },
];

export const SKILLS: { key: SkillKey; label: string; hint: string }[] = [
  { key: "beginner", label: "Beginner", hint: "Easy to learn" },
  { key: "intermediate", label: "Intermediate", hint: "Some board game experience" },
  { key: "experienced", label: "Experienced", hint: "Bring on the rulebook" },
];

/** Read filters from URL search params; null if any are missing or invalid. */
export function parseFilters(params: URLSearchParams): SearchFilters | null {
  const players = Number(params.get("players"));
  const mood = params.get("mood") as MoodKey | null;
  const time = params.get("time") as TimeKey | null;
  const skill = params.get("skill") as SkillKey | null;
  if (!Number.isInteger(players) || players < PLAYER_MIN || players > PLAYER_MAX) return null;
  if (!mood || !MOODS.some((m) => m.key === mood)) return null;
  if (!time || !TIMES.some((t) => t.key === time)) return null;
  if (!skill || !SKILLS.some((s) => s.key === skill)) return null;
  return { players, mood, time, skill };
}

export function moodLabel(key: MoodKey): string {
  return MOODS.find((m) => m.key === key)?.label ?? key;
}

export function timeLabel(key: TimeKey): string {
  return TIMES.find((t) => t.key === key)?.label ?? key;
}

export function skillLabel(key: SkillKey): string {
  return SKILLS.find((s) => s.key === key)?.label ?? key;
}

export function formatPlayers(min: number, max: number): string {
  return min === max ? `${min} players` : `${min}–${max} players`;
}

export function formatTime(min: number | null, max: number | null): string {
  if (!min && !max) return "Time unknown";
  if (!min || !max || min === max) return `${max ?? min} min`;
  return `${min}–${max} min`;
}

export function formatPrice(n: number | null): string {
  return n == null ? "" : `$${n.toFixed(2)}`;
}
