// Every claim on the site carries one of these. Never mark something
// "available" unless it ships in the current Windows installer and was tested.
export type Status = "available" | "beta" | "experimental" | "planned" | "unavailable";

export const statusLabel: Record<Status, string> = {
  available: "Available",
  beta: "Beta",
  experimental: "In testing",
  planned: "Planned",
  unavailable: "Not offered",
};

export const statusHelp: Record<Status, string> = {
  available: "In the Windows installer and tested.",
  beta: "In the installer, still being tested. Expect rough edges.",
  experimental: "Works on the developer's PC only. Not in the public installer.",
  planned: "On the roadmap. Not built yet.",
  unavailable: "Not offered.",
};
