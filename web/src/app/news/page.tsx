import type { Metadata } from "next";
import Link from "next/link";
import { PageHead } from "@/components/page-head";

export const metadata: Metadata = {
  title: "News",
  description: "Announcements and development updates from Grandpa.",
  alternates: { canonical: "/news/" },
};

const posts = [
  { href: "/news/introducing-grandpa/", date: "January 2027", title: "Introducing Grandpa", lead: "An AI assistant that lives on your Windows PC. Free to chat, private by design, and at home in English, Tamil and Thanglish." },
];

export default function NewsPage() {
  return (
    <>
      <PageHead title="News" lead="Announcements and development updates." />
      <ul className="mx-auto max-w-6xl divide-y px-5">
        {posts.map((p) => (
          <li key={p.href} className="py-7">
            <p className="text-sm text-muted-foreground">{p.date}</p>
            <Link href={p.href} className="mt-1 block font-display text-3xl hover:text-primary">{p.title}</Link>
            <p className="mt-2 max-w-2xl text-muted-foreground">{p.lead}</p>
          </li>
        ))}
      </ul>
    </>
  );
}
