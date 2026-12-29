"use client";

import { Moon, Sun } from "lucide-react";
import { useSyncExternalStore } from "react";

function subscribe(cb: () => void) {
  const obs = new MutationObserver(cb);
  obs.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  return () => obs.disconnect();
}
const isLight = () => document.documentElement.classList.contains("light");

export function ThemeToggle() {
  const light = useSyncExternalStore(subscribe, isLight, () => false);
  function flip() {
    const next = !light;
    document.documentElement.classList.toggle("light", next);
    try {
      localStorage.setItem("grandpa-theme", next ? "light" : "dark");
    } catch {
      /* private mode: the choice lasts for this page only */
    }
  }
  return (
    <button
      type="button"
      onClick={flip}
      aria-label={light ? "Use dark mode" : "Use light mode"}
      className="inline-flex size-10 items-center justify-center rounded-full border border-border-strong bg-card text-ink transition-[transform,border-color] duration-400 hover:rotate-[25deg] hover:border-primary"
    >
      {light ? <Moon className="size-4" /> : <Sun className="size-4" />}
    </button>
  );
}
