"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import { Download, LoaderCircle, LogOut, RefreshCw, Search } from "lucide-react";
import { supabase } from "@/lib/supabase";

type Day = { day: string; signups: number; active: number; visitors: number; downloads: number };
type Account = {
  name: string;
  email: string;
  provider: string;
  confirmed: boolean;
  created_at: string;
  last_seen_at: string | null;
  days_active: number;
  downloads: number;
  updates: boolean;
  admin: boolean;
};
type Feedback = { created_at: string; kind: string; message: string; email: string | null; app_version: string | null; source: string | null; status: string | null };
type Dashboard = {
  generated_at: string;
  users: number;
  confirmed: number;
  by_provider: Record<string, number>;
  active_1d: number;
  active_7d: number;
  active_30d: number;
  downloads: number;
  downloaders: number;
  update_emails: number;
  welcome_sent: number;
  visitors_1d: number;
  visitors_7d: number;
  visitors_total: number;
  views_total: number;
  feedback_total: number;
  daily: Day[];
  top_pages: { path: string; views: number }[];
  top_referrers: { ref: string; visitors: number }[];
  feedback: Feedback[];
  accounts: Account[];
};

const PROVIDER_NAMES: Record<string, string> = { email: "Email and password", google: "Google", github: "GitHub" };

const when = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "never";

export function AdminApp() {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  useEffect(() => {
    const auth = supabase().auth;
    auth.getSession().then(({ data }) => setSession(data.session));
    const { data } = auth.onAuthStateChange((_e, s) => setSession(s));
    return () => data.subscription.unsubscribe();
  }, []);

  if (session === undefined) return <Centered><LoaderCircle className="size-6 animate-spin text-primary" aria-label="Loading" /></Centered>;
  if (!session) return <SignIn />;
  return <Board key={session.user.id} email={session.user.email ?? ""} />;
}

function Centered({ children }: { children: React.ReactNode }) {
  return <main className="mx-auto flex min-h-[70vh] max-w-md flex-col items-center justify-center px-5">{children}</main>;
}

function SignIn() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const { error } = await supabase().auth.signInWithPassword({ email, password });
    setBusy(false);
    if (error) setError(/invalid login/i.test(error.message) ? "That email and password do not match." : error.message);
  }

  return (
    <Centered>
      <form onSubmit={submit} className="w-full rounded-[24px] border border-border bg-card-solid p-7 shadow-xl">
        <h1 className="font-display text-2xl font-semibold text-ink">Grandpa admin</h1>
        <p className="mt-2 text-sm text-muted-foreground">Sign in with an admin account.</p>
        <label className="mt-6 block text-sm text-ink">
          Email
          <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2.5" />
        </label>
        <label className="mt-4 block text-sm text-ink">
          Password
          <input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2.5" />
        </label>
        <button type="submit" disabled={busy} className="mt-6 w-full rounded-full bg-ink py-3 font-medium text-background disabled:opacity-60">
          {busy ? "Signing in" : "Sign in"}
        </button>
        {error && <p className="mt-4 text-sm text-red-600" role="alert">{error}</p>}
      </form>
    </Centered>
  );
}

function Board({ email }: { email: string }) {
  const [data, setData] = useState<Dashboard | null | undefined>(undefined);
  const [githubDownloads, setGithubDownloads] = useState<number | null>(null);
  const [query, setQuery] = useState("");
  const [provider, setProvider] = useState("all");

  const load = useCallback(() => {
    fetchDashboard().then(setData);
  }, []);

  useEffect(() => {
    let alive = true;
    fetchDashboard().then((d) => alive && setData(d));
    fetch("https://api.github.com/repos/trhariharasudhan/Grandpa/releases")
      .then((r) => (r.ok ? r.json() : []))
      .then((list: { draft: boolean; assets: { download_count: number }[] }[]) =>
        alive && setGithubDownloads(list.filter((r) => !r.draft).flatMap((r) => r.assets).reduce((n, a) => n + a.download_count, 0)),
      )
      .catch(() => alive && setGithubDownloads(null));
    return () => {
      alive = false;
    };
  }, []);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data?.accounts ?? []).filter(
      (a) => (provider === "all" || a.provider === provider) && (!q || a.name.toLowerCase().includes(q) || a.email.toLowerCase().includes(q)),
    );
  }, [data, query, provider]);

  const signOut = () => void supabase().auth.signOut();

  if (data === undefined) return <Centered><LoaderCircle className="size-6 animate-spin text-primary" aria-label="Loading" /></Centered>;
  if (data === null)
    return (
      <Centered>
        <h1 className="font-display text-2xl font-semibold text-ink">Not an admin account</h1>
        <p className="mt-2 text-center text-muted-foreground">{email} is signed in, but it is not marked admin. Sign in with the admin account.</p>
        <button type="button" onClick={signOut} className="mt-6 rounded-full border border-border px-5 py-2.5 text-ink">Sign out</button>
      </Centered>
    );

  return (
    <main className="mx-auto max-w-6xl px-5 py-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-semibold text-ink">Grandpa admin</h1>
          <p className="mt-1 text-sm text-muted-foreground">Signed in as {email}. Numbers from {when(data.generated_at)}.</p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={() => { setData(undefined); load(); }} className="inline-flex items-center gap-2 rounded-full border border-border px-4 py-2 text-sm text-ink">
            <RefreshCw className="size-4" aria-hidden /> Refresh
          </button>
          <button type="button" onClick={signOut} className="inline-flex items-center gap-2 rounded-full border border-border px-4 py-2 text-sm text-ink">
            <LogOut className="size-4" aria-hidden /> Sign out
          </button>
        </div>
      </div>

      <Section title="People">
        <Tiles>
          <Tile label="Accounts" value={data.users} sub={`${data.confirmed} with a confirmed email or Google/GitHub`} />
          <Tile label="Active today" value={data.active_1d} sub="signed in to the web, app or terminal" />
          <Tile label="Active this week" value={data.active_7d} sub={`${data.active_30d} this month`} />
          <Tile label="Want update emails" value={data.update_emails} sub={`${data.welcome_sent} welcome mails sent`} />
        </Tiles>
        <div className="mt-4 grid gap-3 md:grid-cols-3">
          {Object.entries(data.by_provider)
            .sort((a, b) => b[1] - a[1])
            .map(([p, n]) => (
              <Bar key={p} label={`Signed up with ${PROVIDER_NAMES[p] ?? p}`} value={n} total={data.users} />
            ))}
        </div>
      </Section>

      <Section title="Website and downloads">
        <Tiles>
          <Tile label="Visitors today" value={data.visitors_1d} />
          <Tile label="Visitors this week" value={data.visitors_7d} />
          <Tile label="Visitors in all" value={data.visitors_total} sub={`${data.views_total} page views, one visitor per browser`} />
          <Tile label="Windows downloads" value={data.downloads} sub={`by ${data.downloaders} accounts; GitHub counts ${githubDownloads ?? "-"}`} />
        </Tiles>
      </Section>

      <Section title="Last 14 days">
        <div className="grid gap-4 md:grid-cols-2">
          <Trend label="New accounts" days={data.daily} pick={(d) => d.signups} />
          <Trend label="Active accounts" days={data.daily} pick={(d) => d.active} />
          <Trend label="Site visitors" days={data.daily} pick={(d) => d.visitors} />
          <Trend label="Downloads" days={data.daily} pick={(d) => d.downloads} />
        </div>
      </Section>

      <Section title="Where visitors go and come from (30 days)">
        <div className="grid gap-4 md:grid-cols-2">
          <List rows={data.top_pages.map((p) => [p.path, `${p.views} views`])} empty="No visits yet." />
          <List rows={data.top_referrers.map((r) => [r.ref, `${r.visitors} visitors`])} empty="No outside links yet." />
        </div>
      </Section>

      <Section title={`Accounts (${rows.length} shown)`}>
        <div className="flex flex-wrap items-center gap-3">
          <label className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search name or email" aria-label="Search accounts" className="w-64 rounded-full border border-border bg-background py-2 pl-9 pr-4 text-sm" />
          </label>
          <select value={provider} onChange={(e) => setProvider(e.target.value)} aria-label="Sign-in method" className="rounded-full border border-border bg-background px-4 py-2 text-sm">
            <option value="all">All sign-in methods</option>
            {Object.keys(data.by_provider).map((p) => (
              <option key={p} value={p}>{PROVIDER_NAMES[p] ?? p}</option>
            ))}
          </select>
          <button type="button" onClick={() => exportCsv(rows)} className="inline-flex items-center gap-2 rounded-full border border-border px-4 py-2 text-sm text-ink">
            <Download className="size-4" aria-hidden /> Export CSV
          </button>
        </div>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-muted-foreground">
              <tr>
                {["Name", "Email", "Sign-in", "Joined", "Last seen", "Days active", "Downloads", "Update emails"].map((h) => (
                  <th key={h} className="border-b border-border py-2 pr-4 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((a) => (
                <tr key={a.email}>
                  <td className="border-b border-border py-2 pr-4 text-ink">{a.name}{a.admin ? " (admin)" : ""}</td>
                  <td className="border-b border-border py-2 pr-4">{a.email}{a.confirmed ? "" : " (not confirmed)"}</td>
                  <td className="border-b border-border py-2 pr-4">{PROVIDER_NAMES[a.provider] ?? a.provider}</td>
                  <td className="border-b border-border py-2 pr-4">{when(a.created_at)}</td>
                  <td className="border-b border-border py-2 pr-4">{when(a.last_seen_at)}</td>
                  <td className="border-b border-border py-2 pr-4">{a.days_active}</td>
                  <td className="border-b border-border py-2 pr-4">{a.downloads}</td>
                  <td className="border-b border-border py-2">{a.updates ? "yes" : "no"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-muted-foreground">
          Days active counts the days an account signed in or opened Grandpa. Grandpa does not record how many minutes
          anyone spends, or what they chat about: chats stay on their own PC.
        </p>
      </Section>

      <Section title={`Feedback (${data.feedback_total})`}>
        {data.feedback.length === 0 ? (
          <p className="text-sm text-muted-foreground">No feedback yet.</p>
        ) : (
          <ul className="space-y-3">
            {data.feedback.map((f, i) => (
              <li key={i} className="rounded-[18px] border border-border bg-background/50 p-4 text-sm">
                <p className="text-xs text-muted-foreground">
                  {when(f.created_at)}, {f.kind}{f.app_version ? `, version ${f.app_version}` : ""}{f.source ? `, from ${f.source}` : ""}{f.email ? `, ${f.email}` : ""}
                </p>
                <p className="mt-1 whitespace-pre-wrap text-ink">{f.message}</p>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </main>
  );
}

async function fetchDashboard(): Promise<Dashboard | null> {
  const { data, error } = await supabase().rpc("admin_dashboard");
  return error ? null : ((data as Dashboard | null) ?? null);
}

function exportCsv(rows: Account[]) {
  const cell = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const head = ["name", "email", "sign_in", "confirmed", "joined", "last_seen", "days_active", "downloads", "update_emails"];
  const body = rows.map((a) => [a.name, a.email, a.provider, a.confirmed, a.created_at, a.last_seen_at, a.days_active, a.downloads, a.updates].map(cell).join(","));
  const url = URL.createObjectURL(new Blob([[head.join(","), ...body].join("\n")], { type: "text/csv" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: "grandpa-accounts.csv" });
  link.click();
  URL.revokeObjectURL(url);
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-10">
      <h2 className="font-display text-xl font-semibold text-ink">{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Tiles({ children }: { children: React.ReactNode }) {
  return <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{children}</div>;
}

function Tile({ label, value, sub }: { label: string; value: number | string; sub?: string }) {
  return (
    <div className="rounded-[18px] border border-border bg-card-solid p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 font-display text-3xl font-semibold text-ink">{value}</p>
      {sub && <p className="mt-1 text-xs text-muted-foreground">{sub}</p>}
    </div>
  );
}

function Bar({ label, value, total }: { label: string; value: number; total: number }) {
  const pct = total ? Math.round((value / total) * 100) : 0;
  return (
    <div className="rounded-[18px] border border-border bg-card-solid p-4">
      <div className="flex justify-between text-sm"><span className="text-ink">{label}</span><span className="text-muted-foreground">{value} ({pct}%)</span></div>
      <div className="mt-2 h-2 rounded-full bg-border"><div className="h-2 rounded-full bg-primary" style={{ width: `${pct}%` }} /></div>
    </div>
  );
}

function Trend({ label, days, pick }: { label: string; days: Day[]; pick: (d: Day) => number }) {
  const values = days.map(pick);
  const max = Math.max(1, ...values);
  const total = values.reduce((a, b) => a + b, 0);
  return (
    <div className="rounded-[18px] border border-border bg-card-solid p-4">
      <div className="flex justify-between text-sm"><span className="text-ink">{label}</span><span className="text-muted-foreground">{total} in 14 days</span></div>
      <div className="mt-3 flex h-24 items-end gap-1" role="img" aria-label={`${label} per day: ${values.join(", ")}`}>
        {days.map((d, i) => (
          <div key={d.day} className="flex-1 rounded-t bg-primary/80" style={{ height: `${(values[i] / max) * 100}%`, minHeight: values[i] ? 3 : 1 }} title={`${d.day}: ${values[i]}`} />
        ))}
      </div>
      <div className="mt-1 flex justify-between text-[11px] text-muted-foreground"><span>{days[0]?.day.slice(5)}</span><span>today</span></div>
    </div>
  );
}

function List({ rows, empty }: { rows: string[][]; empty: string }) {
  if (rows.length === 0) return <p className="rounded-[18px] border border-border bg-card-solid p-4 text-sm text-muted-foreground">{empty}</p>;
  return (
    <ul className="rounded-[18px] border border-border bg-card-solid p-2 text-sm">
      {rows.map(([a, b]) => (
        <li key={a} className="flex justify-between gap-4 px-3 py-2"><span className="truncate text-ink">{a}</span><span className="shrink-0 text-muted-foreground">{b}</span></li>
      ))}
    </ul>
  );
}
