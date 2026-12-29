import Link from "next/link";
import { Logo } from "./logo";
import { site } from "@/lib/site";

const columns = [
  {
    title: "Product",
    links: [
      { href: "/product/", label: "What it does" },
      { href: "/models/", label: "Odin models" },
      { href: "/chat/", label: "Grandpa on the web" },
      { href: "/download/", label: "Download" },
      { href: "/releases/", label: "Release notes" },
    ],
  },
  {
    title: "Help",
    links: [
      { href: "/docs/", label: "Documentation" },
      { href: "/docs/troubleshooting/", label: "Troubleshooting" },
      { href: "/docs/faq/", label: "FAQ" },
      { href: site.newIssue, label: "Report a problem" },
    ],
  },
  {
    title: "Trust",
    links: [
      { href: "/security/", label: "Security" },
      { href: "/privacy/", label: "Privacy" },
      { href: "/terms/", label: "Terms" },
      { href: site.securityReport, label: "Report a vulnerability" },
    ],
  },
  {
    title: "Grandpa",
    links: [
      { href: "/about/", label: "About" },
      { href: "/news/", label: "News" },
      { href: "/developers/", label: "Developers" },
      { href: site.repo, label: "GitHub" },
      { href: site.trident, label: "Trident services" },
      { href: site.tridentContact, label: "Contact" },
    ],
  },
];

export function SiteFooter() {
  return (
    <footer className="mt-24 border-t">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-14 md:grid-cols-[1.4fr_repeat(4,1fr)]">
        <div className="space-y-3">
          <Logo />
          <p className="max-w-xs text-sm text-muted-foreground">
            A private AI assistant for Windows. The AI runs on your PC.
          </p>
        </div>
        {columns.map((col) => (
          <nav key={col.title} aria-label={col.title}>
            <h2 className="mb-3 font-sans text-sm font-semibold tracking-normal text-ink">{col.title}</h2>
            <ul className="space-y-2 text-sm text-muted-foreground">
              {col.links.map((l) => (
                <li key={l.href}>
                  {l.href.startsWith("http") ? (
                    <a href={l.href} className="hover:text-foreground" rel="noopener">
                      {l.label}
                    </a>
                  ) : (
                    <Link href={l.href} className="hover:text-foreground">
                      {l.label}
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <p aria-hidden className="foot-word mx-auto max-w-6xl overflow-hidden px-5 pb-[0.12em]">Grandpa</p>
      <div className="border-t">
        <p className="mx-auto max-w-6xl px-5 py-6 text-xs text-muted-foreground">
          Grandpa is a Trident product, made by{" "}
          <a href={site.makerUrl} className="underline underline-offset-2 hover:text-foreground">
            {site.maker}
          </a>
          .
        </p>
      </div>
    </footer>
  );
}
