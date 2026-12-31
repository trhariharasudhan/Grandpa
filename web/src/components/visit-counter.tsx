"use client";

// Counts visits for Grandpa's own usage panel (admin_stats): the page, a
// random id this browser keeps, and the site that linked here. No cookie, no
// IP address and nothing else about the visitor is stored. "Do Not Track"
// turns it off, and the site never waits for it.
import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { SUPABASE_URL } from "@/lib/supabase";

const KEY = "sb_publishable_y8jlv2xu5IP3tX9hLqo6-A_NdCeBEI0";
const ID = "grandpa.visitor";

function visitorId(): string | null {
  try {
    let id = localStorage.getItem(ID);
    if (!id) {
      const bytes = crypto.getRandomValues(new Uint8Array(12));
      id = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
      localStorage.setItem(ID, id);
    }
    return id;
  } catch {
    return null; // private mode or storage off: not counted
  }
}

function referrer(): string | null {
  try {
    if (!document.referrer) return null;
    const host = new URL(document.referrer).hostname;
    return host && host !== location.hostname ? host.slice(0, 100) : null;
  } catch {
    return null;
  }
}

export function VisitCounter() {
  const path = usePathname();
  useEffect(() => {
    if (navigator.doNotTrack === "1" || /^(localhost|127\.0\.0\.1)$/.test(location.hostname)) return;
    const visitor = visitorId();
    if (!visitor) return;
    fetch(`${SUPABASE_URL}/rest/v1/page_views`, {
      method: "POST",
      headers: { apikey: KEY, "Content-Type": "application/json", Prefer: "return=minimal" },
      body: JSON.stringify({ path: (path || "/").slice(0, 200), visitor, ref: referrer() }),
      keepalive: true,
    }).catch(() => {});
  }, [path]);
  return null;
}
