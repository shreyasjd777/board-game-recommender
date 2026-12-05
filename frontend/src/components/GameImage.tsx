/* eslint-disable @next/next/no-img-element */
// Plain <img> keeps BGG images working without the Next image optimizer,
// which counts against Vercel's free tier.

export default function GameImage({ name, src, size = "md" }: { name: string; src: string | null; size?: "md" | "lg" }) {
  const box = size === "lg" ? "h-48 w-48" : "h-24 w-24";
  if (src) {
    return <img src={src} alt="" className={`${box} shrink-0 rounded-lg object-cover`} loading="lazy" />;
  }
  const initials = name
    .split(/\s+/)
    .filter((w) => /^[A-Za-z0-9]/.test(w))
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("");
  return (
    <div
      aria-hidden
      className={`${box} flex shrink-0 items-center justify-center rounded-lg bg-accent-soft text-2xl font-semibold text-accent`}
    >
      {initials}
    </div>
  );
}
