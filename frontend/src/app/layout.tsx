import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Board Game Finder",
  description: "Answer four questions and get board game picks with current prices.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased flex flex-col">
        <header className="border-b border-line">
          <div className="mx-auto max-w-4xl px-4 py-4">
            <Link href="/" className="text-lg font-semibold tracking-tight">
              🎲 Board Game Finder
            </Link>
          </div>
        </header>
        <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-8">{children}</main>
        <footer className="border-t border-line text-sm text-muted">
          <div className="mx-auto max-w-4xl px-4 py-6 flex flex-wrap items-center justify-between gap-2">
            {/* TODO: swap this text for the official "Powered by BGG" logo (required by BGG's API terms). */}
            <a href="https://boardgamegeek.com" target="_blank" rel="noopener noreferrer" className="underline">
              Powered by BoardGameGeek
            </a>
            <span>Prices are checked at most once a day and may have changed.</span>
          </div>
        </footer>
      </body>
    </html>
  );
}
