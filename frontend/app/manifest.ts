import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "ExpenseFlow",
    short_name: "ExpenseFlow",
    description: "Privacy-first, bankless expense ingestion and structured export.",
    start_url: "/dashboard",
    display: "standalone",
    background_color: "#fafafa",
    theme_color: "#fafafa"
  };
}
