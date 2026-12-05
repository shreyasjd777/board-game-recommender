"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { MoodKey, SearchFilters, SkillKey, TimeKey } from "@/lib/api";
import { filtersToQuery } from "@/lib/api";
import { MOODS, PLAYER_MAX, PLAYER_MIN, SKILLS, TIMES } from "@/lib/options";

const chip =
  "rounded-xl border px-4 py-3 text-left transition focus:outline-none focus-visible:ring-2 focus-visible:ring-accent";
const on = "border-accent bg-accent-soft";
const off = "border-line bg-card hover:border-muted";

export default function SearchForm({ initial }: { initial?: SearchFilters | null }) {
  const router = useRouter();
  const [players, setPlayers] = useState(initial?.players ?? 4);
  const [mood, setMood] = useState<MoodKey | null>(initial?.mood ?? null);
  const [time, setTime] = useState<TimeKey | null>(initial?.time ?? null);
  const [skill, setSkill] = useState<SkillKey | null>(initial?.skill ?? null);
  const ready = mood && time && skill;

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!ready) return;
    router.push(`/results?${filtersToQuery({ players, mood, time, skill })}`);
  };

  return (
    <form onSubmit={submit} className="space-y-8">
      <fieldset>
        <legend className="mb-3 font-semibold">How many players?</legend>
        <div className="flex items-center gap-3">
          <button
            type="button"
            aria-label="Fewer players"
            className={`${chip} ${off} px-4 text-xl leading-none`}
            onClick={() => setPlayers((p) => Math.max(PLAYER_MIN, p - 1))}
          >
            −
          </button>
          <output className="w-16 text-center text-3xl font-semibold tabular-nums" aria-live="polite">
            {players}
          </output>
          <button
            type="button"
            aria-label="More players"
            className={`${chip} ${off} px-4 text-xl leading-none`}
            onClick={() => setPlayers((p) => Math.min(PLAYER_MAX, p + 1))}
          >
            +
          </button>
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-3 font-semibold">What mood are you in?</legend>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3" role="radiogroup">
          {MOODS.map((m) => (
            <button
              key={m.key}
              type="button"
              role="radio"
              aria-checked={mood === m.key}
              className={`${chip} ${mood === m.key ? on : off}`}
              onClick={() => setMood(m.key)}
            >
              <span className="mr-2">{m.emoji}</span>
              <span className="font-medium">{m.label}</span>
              <span className="block text-sm text-muted">{m.blurb}</span>
            </button>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-3 font-semibold">How much time do you have?</legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" role="radiogroup">
          {TIMES.map((t) => (
            <button
              key={t.key}
              type="button"
              role="radio"
              aria-checked={time === t.key}
              className={`${chip} ${time === t.key ? on : off} text-center`}
              onClick={() => setTime(t.key)}
            >
              {t.label}
            </button>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-3 font-semibold">Skill level of the group?</legend>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3" role="radiogroup">
          {SKILLS.map((s) => (
            <button
              key={s.key}
              type="button"
              role="radio"
              aria-checked={skill === s.key}
              className={`${chip} ${skill === s.key ? on : off}`}
              onClick={() => setSkill(s.key)}
            >
              <span className="font-medium">{s.label}</span>
              <span className="block text-sm text-muted">{s.hint}</span>
            </button>
          ))}
        </div>
      </fieldset>

      <button
        type="submit"
        disabled={!ready}
        className="w-full rounded-xl bg-accent px-6 py-4 text-lg font-semibold text-white transition disabled:cursor-not-allowed disabled:opacity-40 sm:w-auto"
      >
        Find games
      </button>
      {!ready && <p className="text-sm text-muted">Pick a mood, a time and a skill level to search.</p>}
    </form>
  );
}
