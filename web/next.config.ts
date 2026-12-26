import type { NextConfig } from "next";

// Static export: GitHub Pages serves the built `out/` folder at
// https://trhariharasudhan.github.io/Grandpa/ (no server, no cost).
const nextConfig: NextConfig = {
  output: "export",
  basePath: "/Grandpa",
  trailingSlash: true,
  images: { unoptimized: true },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
