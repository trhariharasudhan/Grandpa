"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { docsNav } from "@/content/docs";
import { cn } from "@/lib/utils";

export function DocsSidebar() {
  const path = usePathname();
  return (
    <nav aria-label="Documentation" className="text-sm">
      {docsNav.map((g) => (
        <div key={g.group} className="mb-7">
          <h2 className="mb-2 font-sans text-xs font-semibold uppercase tracking-wide text-muted-foreground">{g.group}</h2>
          <ul className="space-y-0.5">
            {g.items.map((i) => {
              const href = `/docs/${i.slug}/`;
              const on = path === href || path === href.slice(0, -1);
              return (
                <li key={i.slug}>
                  <Link
                    href={href}
                    aria-current={on ? "page" : undefined}
                    className={cn(
                      "block rounded-md px-2.5 py-1.5 hover:bg-accent",
                      on ? "bg-accent font-medium text-foreground" : "text-muted-foreground",
                    )}
                  >
                    {i.title}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}
