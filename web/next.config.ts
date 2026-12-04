import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // On Vercel, api/price.py is deployed as a Python function at /api/price. Locally,
  // `npm run dev` runs the same handler (dev_api.py) on port 5328 and this proxies to it.
  async rewrites() {
    return process.env.NODE_ENV === "development"
      ? [{ source: "/api/:path*", destination: "http://127.0.0.1:5328/api/:path*" }]
      : [];
  },
};

export default nextConfig;
