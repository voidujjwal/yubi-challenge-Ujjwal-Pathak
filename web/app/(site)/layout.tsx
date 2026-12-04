import type { Metadata, Viewport } from "next";
import Script from "next/script";

// The landing page is built on the taste-skill kit (public/assets, plain files): its own root
// layout, so the test page's Tailwind theme and this page's system.css never meet. The kit's
// scripts run after hydration (next/script afterInteractive): they add classes and move nodes in
// this server-rendered markup, which React never re-renders.

export const metadata: Metadata = {
  title: "bondengine: a bond pricer for rates desks",
  description:
    "Prices fixed-rate bonds from a yield or a clean price in 34-digit decimal arithmetic, with durations, convexity, DV01 and typed errors for bad rows.",
  icons: { icon: { url: "/favicon.svg", type: "image/svg+xml" } },
  openGraph: {
    type: "website",
    title: "bondengine: a bond pricer for rates desks",
    description: "Exact bond prices, yields and risk from a term sheet, the same digits every run.",
    images: ["/share.jpg"],
  },
  twitter: { card: "summary_large_image" },
};

export const viewport: Viewport = { themeColor: "#f7f9f8", viewportFit: "cover" };

const PALETTE = `
html:root {   /* html:root outranks system.css's :root defaults whatever order the links load in */
  --p-bg: #f7f9f8; --p-surface: #ebf0ee; --p-ink: #06525c; --p-muted: #2f737d;
  --p-accent: #06525c; --p-accent-ink: #f7f9f8; --p-action: #06525c; --p-action-ink: #f7f9f8;
  --p-inv-bg: #06525c; --p-inv-surface: #205d66; --p-inv-ink: #f7f9f8; --p-inv-muted: #c1d0d2;
  --p-inv-accent: #f7f9f8; --p-inv-accent-ink: #06525c; --p-inv-action: #f7f9f8; --p-inv-action-ink: #06525c;
  --font-display: "Geist", system-ui, sans-serif;
  --font-text: "Geist", system-ui, sans-serif;
  --font-mono: "Geist Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --display-weight: 500;
  --display-tracking: -0.035em;
  --display-tracking-xl: -0.045em;
}`;

const HEAD_SCRIPT =
  "document.documentElement.classList.add('m-enter');setTimeout(()=>document.documentElement.classList.add('m-enter-done'),700);" +
  "document.documentElement.classList.add('mo-js');setTimeout(()=>document.documentElement.classList.add('mo-safe'),2500)";

const CSS = [
  "system.css", "ui/cards.css", "motion/motion.css", "backgrounds/backgrounds.css", "layout/layout.css",
  "icons/icon.css", "ui/base.css", "ui/window/fragment.css", "ui/terminal-run/fragment.css",
].map((f) => `/assets/${f}`).concat("/site.css");     // the page's own CSS last

export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-type="software" data-radius="sharp" data-ground="sky" data-buttons="solid"
      data-motion="" suppressHydrationWarning>
      <head>
        <meta name="site-kind" content="software" />
        <meta name="page-type" content="software" />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        {/* this layout is the root of every page that uses the font: the rule's _document advice is pages-router */}
        {/* eslint-disable-next-line @next/next/no-page-custom-font */}
        <link rel="stylesheet" precedence="kit-0"
          href="https://fonts.googleapis.com/css2?family=Geist:wght@400..700&family=Geist+Mono:wght@400..500&display=swap" />
        {CSS.map((href, i) => (
          <link key={href} rel="stylesheet" href={href} precedence={`kit-${i + 1}`} />
        ))}
        <style>{PALETTE}</style>
        <script dangerouslySetInnerHTML={{ __html: HEAD_SCRIPT }} />
        {/* the kit's ground tokens must be set before the first paint, so this one script is sync */}
        {/* eslint-disable-next-line @next/next/no-sync-scripts */}
        <script src="/assets/backgrounds/backgrounds.js" />
        <link rel="modulepreload" href="/assets/moments/moments.js" />
        <link rel="modulepreload" href="/assets/moments/lib.js" />
        <link rel="modulepreload" href="/assets/moments/pinned-chapters/moment.js" />
      </head>
      <body suppressHydrationWarning>
        {children}
        <Script type="module" src="/assets/system.js" strategy="afterInteractive" />
        <Script type="module" src="/assets/motion/motion.js" strategy="afterInteractive" />
        <Script type="module" src="/assets/layout/layout.js" strategy="afterInteractive" />
      </body>
    </html>
  );
}
