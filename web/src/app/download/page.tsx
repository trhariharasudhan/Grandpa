import type { Metadata } from "next";
import Link from "next/link";
import { PageHead } from "@/components/page-head";
import { CopyButton } from "@/components/copy-command";
import { DownloadButton } from "@/components/download-button";
import { StatusPill } from "@/components/status-pill";
import { models } from "@/content/models";
import { release } from "@/lib/site";
import type { Status } from "@/content/status";

export const metadata: Metadata = {
  title: "Download",
  description: "Download Grandpa for Windows 10 and 11. One installer sets up the terminal, the desktop app, the voices and the Odin Engine.",
  alternates: { canonical: "/download/" },
};

const platforms: { name: string; status: Status; note: string }[] = [
  { name: "Windows 10 and 11, 64-bit", status: release.published ? "available" : "planned", note: release.published ? "Installer and one-line install." : `First public release ${release.plannedDate}.` },
  { name: "Web browser", status: "beta", note: "Odin Mini and Odin Fast, in the Web app." },
  { name: "macOS", status: "unavailable", note: "Not offered." },
  { name: "Linux", status: "unavailable", note: "Not offered." },
  { name: "Android and iPhone", status: "unavailable", note: "Not offered." },
];

export default function DownloadPage() {
  const facts: [string, string][] = [
    ["Product", "Grandpa desktop app and terminal"],
    ["Version", release.version],
    ["File", release.installerName],
    ["Size", `about ${release.installerSizeMB} MB, plus the Odin Engine (1.8 GB) and one model downloaded during install`],
    ["System", release.os],
    ["Architecture", "x64"],
    ["Release date", release.published ? release.plannedDate : `Planned for ${release.plannedDate}`],
    ["SHA-256", release.sha256 || "Published with the release"],
    ["Code signing", release.signed ? "Signed" : "Not signed yet. Windows shows a warning the first time."],
    ["Licence", "Grandpa terms; open-source parts listed in the NOTICE file"],
  ];
  return (
    <>
      <PageHead title="Get Grandpa for Windows" lead="One installer sets up the terminal, the desktop app, Grandpa's voices, the Odin Engine and the model that fits your PC.">
        <div className="mt-8 flex flex-wrap items-center gap-3">
          <DownloadButton />
          <Link href="/chat/" className="rounded-full border border-border-strong bg-card text-ink transition-colors hover:border-primary hover:text-primary px-5 py-3 font-medium">Use it in your browser</Link>
        </div>
        <p className="mt-4 max-w-2xl text-sm text-muted-foreground">
          Not code-signed yet: Windows warns the first time, and Smart App Control can block Grandpa completely.{" "}
          <a href="#windows-warning" className="underline underline-offset-2 hover:text-foreground">Check before you download</a>.
        </p>
        {!release.published && (
          <p className="mt-4 text-muted-foreground">
            The first public release is being finished and comes out on {release.plannedDate}. Sign in now and tick
            &ldquo;Email me&rdquo; to get a mail the day it is ready.
          </p>
        )}
      </PageHead>
      <div className="mx-auto grid max-w-6xl gap-10 px-5 lg:grid-cols-[1.3fr_1fr]">
        <section>
          <h2 className="text-2xl font-medium">Installer details</h2>
          <dl className="mt-5 divide-y rounded-xl border">
            {facts.map(([k, v]) => (
              <div key={k} className="grid gap-1 px-5 py-3.5 sm:grid-cols-[9rem_1fr]">
                <dt className="text-sm text-muted-foreground">{k}</dt>
                <dd className="min-w-0 wrap-anywhere">
                  {v}
                  {k === "SHA-256" && release.sha256 && <CopyButton text={release.sha256} label="Copy checksum" className="mt-1 flex text-primary hover:underline" />}
                </dd>
              </div>
            ))}
          </dl>
          <h2 className="mt-12 text-2xl font-medium">Why sign in to download</h2>
          <p className="mt-3 text-muted-foreground">
            You sign in once with your email, Google or GitHub. That lets us tell
            you about new versions and security fixes if you want, and count how many people use Grandpa. Your chats and
            files never go to your account: Grandpa runs on your PC. The PowerShell install line is in the same place,
            after you sign in.
          </p>

          <h2 id="windows-warning" className="mt-12 scroll-mt-24 text-2xl font-medium">&ldquo;Windows protected your PC&rdquo;</h2>
          <p className="mt-3 text-muted-foreground">
            Grandpa is not code-signed yet, so Windows warns the first time. Click <strong className="text-foreground">More info</strong>, then{" "}
            <strong className="text-foreground">Run anyway</strong>. The installer checks the Odin Engine&apos;s own signature before it runs it.
          </p>
          <h3 className="mt-8 font-sans text-lg font-semibold tracking-normal">If Smart App Control is on</h3>
          <p className="mt-2 text-muted-foreground">
            Smart App Control is a Windows 11 protection that can block apps that are not code-signed, with no &ldquo;Run
            anyway&rdquo; button. If it blocks Grandpa, the Windows app cannot run on that PC for now. To see whether it is
            on, open Windows Security, App &amp; browser control, Smart App Control settings. We do not ask you to turn
            it off: <Link href="/chat/" className="underline underline-offset-2 hover:text-foreground">Grandpa on the web</Link> needs no install.
          </p>
        </section>
        <aside className="space-y-6">
          <section className="rounded-xl border p-6">
            <h2 className="text-xl font-medium">Will it run on my PC?</h2>
            <ul className="mt-4 space-y-4">
              {models.map((m) => (
                <li key={m.id}>
                  <Link href={`/models/${m.id}/`} className="font-medium hover:text-primary">{m.name}</Link>
                  <p className="text-sm text-muted-foreground">{m.hardware.ram} memory · {m.hardware.disk} · {m.goodFor}</p>
                </li>
              ))}
            </ul>
            <p className="mt-4 text-sm text-muted-foreground">Setup picks for you. A microphone is needed only to talk to Grandpa.</p>
          </section>
          <section className="rounded-xl border p-6">
            <h2 className="text-xl font-medium">Platforms</h2>
            <ul className="mt-4 space-y-3">
              {platforms.map((p) => (
                <li key={p.name} className="flex items-start justify-between gap-3">
                  <span>
                    <span className="block">{p.name}</span>
                    <span className="text-sm text-muted-foreground">{p.note}</span>
                  </span>
                  <StatusPill status={p.status} />
                </li>
              ))}
            </ul>
          </section>
        </aside>
      </div>
    </>
  );
}
