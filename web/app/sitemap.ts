import type { MetadataRoute } from "next";

const site = process.env.BETTER_AUTH_URL ?? "http://localhost:3000";

export default function sitemap(): MetadataRoute.Sitemap {
  return ["", "/search", "/library", "/compare", "/contradictions", "/evaluation", "/privacy"].map((path) => ({
    url: site + path,
  }));
}
