# bondengine web: overview and test page

Two pages on top of the Python engine, both calling `/api/price`, a Python function that runs
`bondengine` and returns JSON:
- **`/`**: the overview, built with the taste-skill kit (plain CSS and JS in `public/assets`,
  MIT). Its app window prices nine term sheets live; nothing on it is a mock number.
- **`/test`**: the test page (Tailwind, Motion, Recharts). You fill in a bond and a quote; it
  re-prices 300 ms after the last edit and cancels stale requests.

```
web/
  api/price.py        Vercel Python function (stdlib only): transport around bondengine/webapi.py
  dev_api.py          the same handler on 127.0.0.1:5328 for local development
  scripts/dev.mjs     `npm run dev`: dev_api.py + next dev (next.config.ts proxies /api to it)
  scripts/sync-engine.mjs   copies ../src/bondengine and ../data/holidays.json into api/_engine
  app/(site)/         `/`: its own root layout loads the kit; page.tsx is the markup
  app/(app)/test/     `/test`: the pricing app, with the Tailwind theme
  components/landing/ the overview's live pricer (a client component; the kit never touches it)
  components/, lib/   the test page; lib/ (API client, exact decimal text) is shared
  public/assets/      the 21 kit files the overview loads, and the kit's licence
  public/site.css     the overview's own CSS (inside its visuals only)
```

The two pages have separate root layouts, so moving between them is a full page load and the
kit's CSS never meets Tailwind's.

## Run locally

```bash
cd web && npm install && npm run dev      # http://localhost:3000
```

`npm run dev` needs `uv` (it runs the API with the repository's pinned Python) or a Python 3.12
on PATH as `python3`.

## Precision

- **Strings both ways.** Numbers travel as strings in both directions, and the server parses
  JSON with `parse_float=Decimal`. A typed `0.1` reaches the engine as exactly `0.1`.
- **No arithmetic on prices in the browser.** Percent ↔ rate is done by moving the decimal
  point in the text (`lib/decimal.ts`).
- **Exact values on screen.** Tiles, tooltips and the cash-flow table show the engine's
  strings. Charts plot floats only to place pixels.
- **Same digits as the CSV path.** The endpoint calls `batch.analyse`, the function every CSV
  row goes through, so the page and `bondengine price` agree digit for digit.
  `tests/test_webapi.py` pins this, and the error contract (400 / 413 / 422 with type, code
  and message).

## Deploying to Vercel (not yet verified)

Set the Vercel project's Root Directory to `web`. Next.js deploys as usual, and
`api/price.py` becomes a Python function at `/api/price`. The function also needs the
engine:
- **What `npm run build` does.** It runs `sync-engine` first, which copies the engine into
  `api/_engine`. This folder is git-ignored, because `../src` is the only source.
- **The unverified part.** Whether Vercel's Python builder picks up a folder generated during
  the Next.js build has not been tested.
- **If it doesn't.** Run `npm run sync-engine` locally, then deploy with the Vercel CLI from
  `web/`, or commit `api/_engine` on a deploy branch.

The function runs one bond per request, in milliseconds (engine time is shown in the page
header), well inside the free plan's limits.
