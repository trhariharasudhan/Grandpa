import type { Metadata } from "next";
import { PageHead } from "@/components/page-head";
import { StatusPill } from "@/components/status-pill";
import type { Status } from "@/content/status";

export const metadata: Metadata = {
  title: "What Grandpa does",
  description: "Every Grandpa feature with its real status: available, beta, in testing or planned.",
  alternates: { canonical: "/product/" },
};

const groups: { title: string; lead: string; items: { name: string; status: Status; body: string }[] }[] = [
  {
    title: "Talk",
    lead: "In the terminal and the desktop app.",
    items: [
      { name: "Chat in English, Tamil and Thanglish", status: "available", body: "Replies stream as they are written. Stop a reply at any time." },
      { name: "Grandpa's own voice", status: "available", body: "Replies read aloud in English or Tamil, made on your PC." },
      { name: "Talking by microphone", status: "beta", body: "Speech turned into text on your PC. English is more accurate than Tamil for now." },
      { name: "Web search with sources", status: "available", body: "Only when you ask. The answer links to what it read." },
    ],
  },
  {
    title: "Remember and organise",
    lead: "All stored on your PC.",
    items: [
      { name: "Memory you control", status: "available", body: "See, add and forget every memory." },
      { name: "Reminders and notes", status: "available", body: "Set by asking. Listed and cancelled with a command." },
      { name: "Projects", status: "available", body: "Group chats and give Grandpa instructions for all of them." },
      { name: "Skills", status: "available", body: "Your own reusable instructions, as SKILL.md files." },
      { name: "Files and documents", status: "available", body: "Attach text, code, PDF, Word, PowerPoint and Excel files and ask about them." },
    ],
  },
  {
    title: "Models",
    lead: "Local first.",
    items: [
      { name: "Three Odin models", status: "available", body: "Mini, Fast and Brain, picked for your PC by setup." },
      { name: "Odin Mini and Odin Fast in the browser", status: "beta", body: "Runs on your device with WebGPU. Chat only." },
      { name: "Your own cloud keys", status: "beta", body: "Optional: add a key for a cloud model in the app's Models page." },
      { name: "A model trained by us", status: "planned", body: "After the first release." },
    ],
  },
  {
    title: "Your PC",
    lead: "The terminal and the app only chat. PC control is separate.",
    items: [
      { name: "Grandpa Spider", status: "experimental", body: "A ring on your screen that hears you, sees the screen and works your PC, asking before anything risky. Not in the installer." },
      { name: "Automations and multi-step tasks", status: "planned", body: "Built on the same safe action layer as Spider." },
      { name: "Phone app", status: "planned", body: "Not offered yet." },
    ],
  },
];

export default function ProductPage() {
  return (
    <>
      <PageHead title="What Grandpa does" lead="Every feature, with its real status. Available means it is in the Windows installer and was tested." />
      <div className="mx-auto max-w-6xl space-y-16 px-5">
        {groups.map((g) => (
          <section key={g.title} className="grid gap-6 lg:grid-cols-[16rem_1fr]">
            <div>
              <h2 className="text-2xl font-medium">{g.title}</h2>
              <p className="mt-2 text-muted-foreground">{g.lead}</p>
            </div>
            <ul className="divide-y rounded-xl border">
              {g.items.map((it) => (
                <li key={it.name} className="flex flex-col gap-2 px-6 py-5 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
                  <span>
                    <span className="block font-medium">{it.name}</span>
                    <span className="text-muted-foreground">{it.body}</span>
                  </span>
                  <StatusPill status={it.status} className="shrink-0" />
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  );
}
