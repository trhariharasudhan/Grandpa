import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Prose } from "@/components/prose";
import { docSlugs, docTitle, type DocSlug } from "@/content/docs";
import { docPages } from "@/content/doc-pages";
import { site } from "@/lib/site";

export const dynamicParams = false;

export function generateStaticParams() {
  return docSlugs.map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: PageProps<"/docs/[slug]">): Promise<Metadata> {
  const { slug } = await params;
  const title = docTitle(slug);
  if (!title) return {};
  return {
    title: `${title} · Docs`,
    description: docPages[slug as DocSlug].lead,
    alternates: { canonical: `/docs/${slug}/` },
  };
}

export default async function DocPage({ params }: PageProps<"/docs/[slug]">) {
  const { slug } = await params;
  const title = docTitle(slug);
  if (!title) notFound();
  const page = docPages[slug as DocSlug];
  const i = docSlugs.indexOf(slug as DocSlug);
  const prev = i > 0 ? docSlugs[i - 1] : undefined;
  const next = i < docSlugs.length - 1 ? docSlugs[i + 1] : undefined;
  return (
    <article>
      <p className="text-sm text-muted-foreground">
        <Link href="/docs/" className="hover:text-foreground">Docs</Link> / {title}
      </p>
      <h1 className="mt-3 text-4xl font-medium md:text-5xl">{title}</h1>
      <p className="mt-4 max-w-2xl text-lg text-muted-foreground">{page.lead}</p>
      <Prose className="mt-8">{page.body}</Prose>
      <nav aria-label="More docs" className="mt-16 flex flex-wrap justify-between gap-4 border-t pt-6 text-sm">
        {prev ? <Link href={`/docs/${prev}/`} className="text-primary hover:underline">&larr; {docTitle(prev)}</Link> : <span />}
        {next ? <Link href={`/docs/${next}/`} className="text-primary hover:underline">{docTitle(next)} &rarr;</Link> : <span />}
      </nav>
      <p className="mt-6 text-sm text-muted-foreground">
        Something wrong or missing here? <a href={site.newIssue} className="underline underline-offset-2">Tell us on GitHub</a>.
      </p>
    </article>
  );
}
