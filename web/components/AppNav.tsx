"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/test", label: "Price a bond" },
  { href: "/batch", label: "Price a file" },
  { href: "/docs", label: "Docs" },
];

/** The nav shared by the three working pages. */
export default function AppNav() {
  const path = usePathname();
  return (
    <nav className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4" aria-label="Main">
      <Link href="/" className="text-xl font-medium tracking-tight">bondengine</Link>
      <div className="flex flex-wrap items-center gap-1 text-sm">
        {LINKS.map((l) => {
          const here = path === l.href;
          return (
            <Link key={l.href} href={l.href} aria-current={here ? "page" : undefined}
              className={`rounded-lg px-3 py-1.5 transition-[background-color,color,scale] duration-150 active:scale-[0.97] ${
                here ? "bg-surface-2 text-ink" : "text-ink-2 hover:bg-surface-2/60 hover:text-ink"}`}>
              {l.label}
            </Link>
          );
        })}
        <Link href="/" className="px-3 py-1.5 text-ink-2 underline-offset-4 hover:text-ink hover:underline">Overview</Link>
      </div>
    </nav>
  );
}
