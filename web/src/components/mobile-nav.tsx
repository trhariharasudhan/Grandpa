"use client";

import Link from "next/link";
import { Menu } from "lucide-react";
import { useState } from "react";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { mainNav } from "./nav";

export function MobileNav() {
  const [open, setOpen] = useState(false);
  return (
    <div className="lg:hidden">
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetTrigger
          aria-label="Open menu"
          className="inline-flex size-9 items-center justify-center rounded-md hover:bg-accent"
        >
          <Menu className="size-5" />
        </SheetTrigger>
        <SheetContent side="right" className="bg-background">
          <SheetHeader>
            <SheetTitle className="font-display text-lg">Grandpa</SheetTitle>
          </SheetHeader>
          <nav aria-label="Main" className="px-4">
            <ul className="grid gap-1">
              {mainNav.map((item) => (
                <li key={item.href}>
                  <Link href={item.href} onClick={() => setOpen(false)} className="block rounded-md px-3 py-2.5 text-base hover:bg-accent">
                    {item.label}
                  </Link>
                </li>
              ))}
              <li>
                <Link
                  href="/download/"
                  onClick={() => setOpen(false)}
                  className="mt-3 block rounded-full bg-btn text-btn-ink transition-[background,color,box-shadow] hover:bg-violet hover:text-white hover:shadow-[0_16px_40px_-14px_rgba(98,68,197,0.8)] px-3 py-2.5 text-center font-medium "
                >
                  Download for Windows
                </Link>
              </li>
            </ul>
          </nav>
        </SheetContent>
      </Sheet>
    </div>
  );
}
