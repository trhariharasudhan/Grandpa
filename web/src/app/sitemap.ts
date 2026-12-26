import type { MetadataRoute } from "next";
import { site } from "@/lib/site";
import { docSlugs } from "@/content/docs";
import { models } from "@/content/models";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  const pages = ["", "product/", "models/", "try/", "download/", "docs/", "releases/", "security/", "privacy/", "terms/", "about/", "developers/", "news/", "news/introducing-grandpa/"];
  const all = [
    ...pages,
    ...models.map((m) => `models/${m.id}/`),
    ...docSlugs.map((s) => `docs/${s}/`),
  ];
  return all.map((p) => ({ url: `${site.url}/${p}`, lastModified: new Date("2026-12-26") }));
}
