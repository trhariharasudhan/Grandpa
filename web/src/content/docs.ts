export const docsNav = [
  {
    group: "Start here",
    items: [
      { slug: "getting-started", title: "Getting started" },
      { slug: "install", title: "Install on Windows" },
      { slug: "first-chat", title: "Your first chat" },
    ],
  },
  {
    group: "Using Grandpa",
    items: [
      { slug: "desktop-app", title: "Desktop app" },
      { slug: "commands", title: "Terminal commands" },
      { slug: "models", title: "Choosing a model" },
      { slug: "memory", title: "Memory" },
      { slug: "voice", title: "Voice" },
      { slug: "reminders-notes", title: "Reminders and notes" },
      { slug: "web-search", title: "Web search" },
    ],
  },
  {
    group: "Help",
    items: [
      { slug: "troubleshooting", title: "Troubleshooting" },
      { slug: "faq", title: "FAQ" },
      { slug: "uninstall", title: "Update and uninstall" },
    ],
  },
  {
    group: "How it works",
    items: [
      { slug: "architecture", title: "Architecture" },
    ],
  },
] as const;

export type DocSlug = (typeof docsNav)[number]["items"][number]["slug"];
export const docSlugs: DocSlug[] = docsNav.flatMap((g) => g.items.map((i) => i.slug));
export function docTitle(slug: string) {
  for (const g of docsNav) for (const i of g.items) if (i.slug === slug) return i.title;
  return undefined;
}
