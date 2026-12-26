import type { Metadata } from "next";
import { PageHead } from "@/components/page-head";
import { StatusPill } from "@/components/status-pill";
import type { Status } from "@/content/status";

export const metadata: Metadata = {
  title: "Developers",
  description: "What developers can build on Grandpa today and what is planned.",
  alternates: { canonical: "/developers/" },
};

const items: { name: string; status: Status; body: string }[] = [
  { name: "Skills (SKILL.md)", status: "available", body: "Write your own instructions as a SKILL.md file and add it in the app's Skills page." },
  { name: "Your own cloud model keys", status: "beta", body: "Point Grandpa at a cloud model with your own key from the app's Models page." },
  { name: "Local REST API", status: "planned", body: "An OpenAI-style API on your own PC, with a key. Exists in development; not offered in the public release." },
  { name: "Plugins and MCP connectors", status: "planned", body: "Tools from other apps, each with its own permissions." },
  { name: "Python and JavaScript SDKs", status: "planned", body: "After the local API is offered." },
];

export default function DevelopersPage() {
  return (
    <>
      <PageHead title="Build on Grandpa" lead="What you can extend today, and what is planned. Nothing here is offered until it is in the public installer." />
      <div className="mx-auto max-w-6xl px-5">
        <ul className="divide-y rounded-xl border">
          {items.map((it) => (
            <li key={it.name} className="flex flex-col gap-2 px-6 py-5 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
              <span>
                <span className="block font-medium">{it.name}</span>
                <span className="text-muted-foreground">{it.body}</span>
              </span>
              <StatusPill status={it.status} className="shrink-0" />
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
