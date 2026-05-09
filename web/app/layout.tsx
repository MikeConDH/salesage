import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import "./globals.css";
import { SponsorIcon } from "@/components/SponsorIcon";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Salesage",
  description: "Adaptive Sales Claw — autonomous agent panel for the post-meeting workflow",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col bg-[var(--background)] text-[var(--foreground)]">
        <header className="sticky top-0 z-20 border-b border-white/5 bg-[var(--background)]/80 backdrop-blur-md">
          <div className="mx-auto flex h-16 w-full max-w-7xl items-center gap-3 px-4 text-sm">
            <Link href="/" className="flex items-center gap-2.5 text-3xl font-semibold tracking-tight">
              <span className="inline-block h-3 w-3 rounded-full bg-[var(--codex)] shadow-[0_0_12px] shadow-[var(--codex-glow)]" />
              Salesage
            </Link>
            <span className="text-xs text-[var(--muted-foreground)]">Adaptive Sales Claw</span>
            <span className="ml-auto text-xs text-[var(--muted-foreground)]">
              Logged in as <span className="text-[var(--foreground)]">Mike</span> · Sales Rep
            </span>
          </div>
        </header>
        <main className="flex-1">{children}</main>
        <footer className="border-t border-white/5 px-4 py-2 text-center text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
          <span className="inline-flex flex-wrap items-center justify-center gap-x-3 gap-y-1">
            <span className="inline-flex items-center gap-1.5">
              <SponsorIcon sponsor="vultr" size={12} /> Hosted on Vultr · us-west
            </span>
            <span aria-hidden="true">·</span>
            <span className="inline-flex items-center gap-1.5">
              <SponsorIcon sponsor="tavily" size={12} /> Tavily grounded
            </span>
            <span aria-hidden="true">·</span>
            <span className="inline-flex items-center gap-1.5">
              <SponsorIcon sponsor="qdrant" size={12} /> Qdrant memory
            </span>
            <span aria-hidden="true">·</span>
            <span className="inline-flex items-center gap-1.5">
              <SponsorIcon sponsor="codex" size={12} /> OpenAI Codex
            </span>
          </span>
        </footer>
      </body>
    </html>
  );
}
