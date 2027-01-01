import { release } from "@/lib/site";
import type { Metadata } from "next";
import Link from "next/link";
import { docsNav } from "@/content/docs";
import { docPages } from "@/content/doc-pages";

export const metadata: Metadata = {
  title: "Documentation",
  description: "Install Grandpa, chat in the terminal and the desktop app, pick a model, and fix common problems.",
  alternates: { canonical: "/docs/" },
};

export default function DocsHome() {
  return (
    <>
      <h1 className="text-4xl font-medium md:text-5xl">Documentation</h1>
      <p className="mt-4 max-w-2xl text-lg text-muted-foreground">
        Everything for Grandpa {release.version}: install, everyday use, and fixes for common problems.
      </p>
      <div className="mt-12 grid gap-10 md:grid-cols-2">
        {docsNav.map((g) => (
          <section key={g.group}>
            <h2 className="mb-4 text-xl font-medium">{g.group}</h2>
            <ul className="space-y-4">
              {g.items.map((i) => (
                <li key={i.slug}>
                  <Link href={`/docs/${i.slug}/`} className="font-medium text-primary hover:underline">
                    {i.title}
                  </Link>
                  <p className="text-sm text-muted-foreground">{docPages[i.slug].lead}</p>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  );
}
