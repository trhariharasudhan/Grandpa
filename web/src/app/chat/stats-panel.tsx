"use client";

import { useEffect, useState } from "react";
import { X, LoaderCircle } from "lucide-react";
import { supabase } from "@/lib/supabase";
import { release } from "@/lib/site";

type Stats = {
  users: number;
  new_7d: number;
  active_1d: number;
  active_7d: number;
  active_30d: number;
  downloads: number;
  downloaders: number;
  update_emails: number;
  welcome_sent?: number;
  visitors_1d?: number;
  visitors_7d?: number;
  visitors_total?: number;
  views_7d?: number;
  top_pages?: { path: string; views: number }[];
  by_provider: Record<string, number>;
  recent: { name: string; email: string; created_at: string; last_seen_at: string | null; updates: boolean; downloads: number }[];
};

// Only for accounts marked admin in the database: admin_stats() returns
// nothing for everyone else, so this panel never shows for them.
export async function loadStats(): Promise<Stats | null> {
  const { data, error } = await supabase().rpc("admin_stats");
  return error ? null : ((data as Stats | null) ?? null);
}

export function StatsPanel({ onClose }: { onClose: () => void }) {
  const [stats, setStats] = useState<Stats | null | undefined>(undefined);
  const [downloads, setDownloads] = useState<number | null>(null);

  useEffect(() => {
    let alive = true;
    loadStats().then((s) => alive && setStats(s));
    fetch("https://api.github.com/repos/trhariharasudhan/Grandpa/releases")
      .then((r) => (r.ok ? r.json() : []))
      .then((list: { draft: boolean; prerelease: boolean; assets: { download_count: number }[] }[]) => {
        if (!alive) return;
        const total = list
          .filter((r) => !r.draft && !r.prerelease)
          .flatMap((r) => r.assets)
          .reduce((n, a) => n + a.download_count, 0);
        setDownloads(total);
      })
      .catch(() => alive && setDownloads(null));
    return () => {
      alive = false;
    };
  }, []);

  const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "never");

  return (
    <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-black/50 p-4 md:p-10" role="dialog" aria-modal="true" aria-label="Grandpa usage" onClick={(e) => e.target === e.currentTarget && onClose()} onKeyDown={(e) => e.key === "Escape" && onClose()} tabIndex={-1}>
      <div className="w-full max-w-3xl rounded-[24px] border border-border bg-card-solid p-6 shadow-2xl md:p-8">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-2xl font-semibold text-ink">Grandpa usage</h2>
          <button type="button" onClick={onClose} className="rounded-lg p-2 text-muted-foreground hover:text-ink" aria-label="Close">
            <X className="size-5" />
          </button>
        </div>
        {stats === undefined ? (
          <LoaderCircle className="mt-8 size-6 animate-spin text-primary" aria-label="Loading" />
        ) : stats === null ? (
          <p className="mt-6 text-muted-foreground">Could not load the numbers. Sign out and in again, then retry.</p>
        ) : (
          <>
            <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
              <Tile label="Accounts" value={stats.users} sub={`${stats.new_7d} new this week`} />
              <Tile label="Active today" value={stats.active_1d} />
              <Tile label="Active this week" value={stats.active_7d} sub={`${stats.active_30d} this month`} />
              <Tile
                label="Windows downloads"
                value={stats.downloads}
                sub={`by ${stats.downloaders} accounts; GitHub counts ${downloads ?? "–"}${release.published ? "" : " (from release day)"}`}
              />
            </div>
            <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-4">
              <Tile label="Site visitors today" value={stats.visitors_1d ?? 0} />
              <Tile label="Visitors this week" value={stats.visitors_7d ?? 0} sub={`${stats.views_7d ?? 0} page views`} />
              <Tile label="Visitors in all" value={stats.visitors_total ?? 0} sub="one per browser" />
              <Tile label="Welcome mails sent" value={stats.welcome_sent ?? 0} />
            </div>
            {stats.top_pages && stats.top_pages.length > 0 && (
              <p className="mt-3 text-sm text-muted-foreground">
                Most visited this week: {stats.top_pages.map((t) => `${t.path} (${t.views})`).join(", ")}
              </p>
            )}
            <p className="mt-3 text-sm text-muted-foreground">
              {stats.update_emails} {stats.update_emails === 1 ? "account wants" : "accounts want"} an email when a new version is out.
            </p>
            <p className="mt-4 text-sm text-muted-foreground">
              Sign-in methods:{" "}
              {Object.entries(stats.by_provider)
                .map(([k, v]) => `${k} ${v}`)
                .join(", ") || "none yet"}
              . Active means signed in to Grandpa (the web, the app or the terminal) in that time.
            </p>
            <h3 className="mt-8 font-display text-lg font-semibold text-ink">Newest accounts</h3>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-muted-foreground">
                  <tr>
                    <th className="border-b border-border py-2 pr-4 font-medium">Name</th>
                    <th className="border-b border-border py-2 pr-4 font-medium">Email</th>
                    <th className="border-b border-border py-2 pr-4 font-medium">Joined</th>
                    <th className="border-b border-border py-2 pr-4 font-medium">Last seen</th>
                    <th className="border-b border-border py-2 pr-4 font-medium">Downloads</th>
                    <th className="border-b border-border py-2 font-medium">Update emails</th>
                  </tr>
                </thead>
                <tbody>
                  {stats.recent.map((u) => (
                    <tr key={u.email}>
                      <td className="border-b border-border py-2 pr-4 text-ink">{u.name}</td>
                      <td className="border-b border-border py-2 pr-4">{u.email}</td>
                      <td className="border-b border-border py-2 pr-4">{when(u.created_at)}</td>
                      <td className="border-b border-border py-2 pr-4">{when(u.last_seen_at)}</td>
                      <td className="border-b border-border py-2 pr-4">{u.downloads}</td>
                      <td className="border-b border-border py-2">{u.updates ? "yes" : "no"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function Tile({ label, value, sub }: { label: string; value: number | string; sub?: string }) {
  return (
    <div className="rounded-[18px] border border-border bg-background/50 p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 font-display text-3xl font-semibold text-ink">{value}</p>
      {sub && <p className="mt-1 text-xs text-muted-foreground">{sub}</p>}
    </div>
  );
}
