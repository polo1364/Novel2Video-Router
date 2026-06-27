import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Novel2Video Studio",
  description: "本地小說轉影片工作室",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="zh-Hant">
      <body className="min-h-screen">
        <header className="border-b border-slate-800 bg-slate-900/60">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
            <Link href="/" className="text-lg font-semibold text-white">
              Novel2Video <span className="text-indigo-400">Studio</span>
            </Link>
            <span className="rounded-full bg-slate-800 px-3 py-1 text-xs text-slate-300">
              本地 MVP · mock pipeline
            </span>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
