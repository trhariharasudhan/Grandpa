import Link from "next/link";
import { GitBranch } from "lucide-react";
import { site } from "@/lib/site";
import { Logo } from "./logo";
import { MobileNav } from "./mobile-nav";
import { ThemeToggle } from "./theme-toggle";
import { mainNav } from "./nav";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/90 backdrop-blur">
      <div className="relative mx-auto flex h-[70px] max-w-6xl items-center gap-6 px-5">
        <Logo />
        <nav aria-label="Main" className="mx-auto hidden lg:block">
          <ul className="flex items-center gap-0.5 rounded-full border border-border bg-background/85 p-1">
            {mainNav.map((item) => (
              <li key={item.href}>
                <Link
                  href={item.href}
                  className="block rounded-full px-3.5 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-ink"
                >
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <div className="ml-auto flex items-center gap-2 lg:ml-0">
          <a
            href={site.repo}
            rel="noopener"
            className="hidden items-center gap-1.5 rounded-full px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-ink md:inline-flex"
          >
            <GitBranch className="size-4" aria-hidden /> GitHub
          </a>
          <ThemeToggle />
          <Link
            href="/download/"
            className="hidden rounded-full bg-btn text-btn-ink transition-[background,color,box-shadow] hover:bg-violet hover:text-white hover:shadow-[0_16px_40px_-14px_rgba(98,68,197,0.8)] px-4 py-2 text-sm font-semibold  sm:inline-block"
          >
            Download
          </Link>
          <MobileNav />
        </div>
      </div>
    </header>
  );
}
