import type { Metadata } from "next";
import Link from "next/link";
import { PageHead } from "@/components/page-head";
import { StatusPill } from "@/components/status-pill";
import { release, site } from "@/lib/site";
import type { Status } from "@/content/status";

export const metadata: Metadata = {
  title: "Release notes",
  description: "What is in each version of Grandpa, known issues and security notes.",
  alternates: { canonical: "/releases/" },
};

const whatsIn: { text: string; status: Status }[] = [
  { text: "Chat in the terminal and the desktop app, in English, Tamil and Thanglish.", status: "available" },
  { text: "Reminders, notes and memory you control.", status: "available" },
  { text: "Web search with a short answer and its sources.", status: "available" },
  { text: "Grandpa's own voice in English and Tamil, made on your PC.", status: "available" },
  { text: "One installer that brings the Odin Engine (inside Grandpa's folder) and the right Odin model for your PC.", status: "available" },
  { text: "Talking by microphone.", status: "beta" },
];

export default function ReleasesPage() {
  return (
    <>
      <PageHead title="Release notes" lead="What is in each version of Grandpa." />
      <div className="mx-auto max-w-6xl px-5">
        <article className="rounded-xl border">
          <header className="flex flex-wrap items-center justify-between gap-4 border-b px-7 py-6">
            <div>
              <p className="text-sm text-muted-foreground">Latest · {release.os}</p>
              <h2 className="mt-1 text-3xl font-medium">Grandpa {release.version}</h2>
            </div>
            <StatusPill status={release.published ? "available" : "planned"} />
          </header>
          <div className="grid gap-10 px-7 py-7 lg:grid-cols-[1.3fr_1fr]">
            <div className="min-w-0 space-y-10">
              <section>
                <h3 className="font-sans text-lg font-semibold tracking-normal">Fixed since 1.0.1</h3>
                <ul className="mt-4 list-disc space-y-2 pl-5 text-muted-foreground">
                  <li>Reminders now arrive when the app is closed. In 1.0.1 they did not.</li>
                  <li>After an update, Grandpa shows its new version number.</li>
                  <li>The note under a new reminder gives the command that really works.</li>
                </ul>
              </section>
              <section>
                <h3 className="font-sans text-lg font-semibold tracking-normal">What you get</h3>
                <ul className="mt-4 space-y-3">
                  {whatsIn.map((w) => (
                    <li key={w.text} className="flex items-start justify-between gap-4">
                      <span>{w.text}</span>
                      <StatusPill status={w.status} className="shrink-0" />
                    </li>
                  ))}
                </ul>
              </section>
              <section>
                <h3 className="font-sans text-lg font-semibold tracking-normal">Safety and privacy</h3>
                <ul className="mt-4 list-disc space-y-2 pl-5 text-muted-foreground">
                  <li>The terminal and the app only chat; they never open, change or delete anything on your PC.</li>
                  <li>A safety note appears under any answer that tells you to switch off a security check.</li>
                  <li>The installer runs the Odin Engine only if it carries its maker&apos;s valid signature.</li>
                  <li>Crafted Word, PowerPoint and Excel files are refused before they are read.</li>
                  <li>Uninstalling keeps your chats and memory unless you choose to delete them.</li>
                </ul>
              </section>
              <section>
                <h3 className="font-sans text-lg font-semibold tracking-normal">Known issues</h3>
                <ul className="mt-4 list-disc space-y-2 pl-5 text-muted-foreground">
                  <li>Windows shows &ldquo;Windows protected your PC&rdquo; the first time: More info, then Run anyway.</li>
                  <li>
                    Windows 11&apos;s Smart App Control, if it is on, can block Grandpa completely, because Grandpa is not
                    code-signed yet. <Link href="/download/#windows-warning" className="underline underline-offset-2">What to do</Link>.
                  </li>
                  <li>On a laptop without a graphics card, Odin Brain answers slowly; Odin Fast is the better pick.</li>
                  <li>Odin Mini&apos;s Tamil answers are basic.</li>
                  <li>Grandpa Spider (PC control by voice) is in testing and off.</li>
                </ul>
              </section>
            </div>
            <aside className="min-w-0">
              <dl className="divide-y rounded-lg border text-sm">
                {[
                  ["Date", release.published ? release.plannedDate : `Planned for ${release.plannedDate}`],
                  ["Installer", `${release.installerName}, about ${release.installerSizeMB} MB`],
                  ["SHA-256", release.sha256 || "Published with the release"],
                  ["Code signing", release.signed ? "Signed" : "Not signed yet"],
                  ["Upgrade", "Run the new installer over the old one; your data stays."],
                ].map(([k, v]) => (
                  <div key={k} className="px-4 py-3">
                    <dt className="text-muted-foreground">{k}</dt>
                    <dd className="mt-0.5 wrap-anywhere">{v}</dd>
                  </div>
                ))}
              </dl>
              <p className="mt-4 text-sm text-muted-foreground">
                Downloads and older versions live on <a href={site.releases} className="underline underline-offset-2">GitHub Releases</a>. Older versions: 1.0.1, the first public release.
              </p>
              <p className="mt-2 text-sm text-muted-foreground">
                Security advisories: none. <Link href="/security/" className="underline underline-offset-2">How to report one</Link>.
              </p>
            </aside>
          </div>
        </article>
      </div>
    </>
  );
}
