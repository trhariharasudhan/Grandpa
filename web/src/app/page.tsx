import Link from "next/link";
import { ArrowRight, Cpu, Eye, HardDrive, Lock, MessageSquareText, Mic, Terminal, AppWindow, BrainCircuit } from "lucide-react";
import { HeroStage } from "@/components/hero-stage";
import { DownloadButton } from "@/components/download-button";
import { StatusPill } from "@/components/status-pill";
import { models, testLaptop } from "@/content/models";
import { asset, release, site } from "@/lib/site";
import type { Status } from "@/content/status";

const waysIn: { icon: typeof Terminal; title: string; status: Status; body: string }[] = [
  {
    icon: Terminal,
    title: "Terminal",
    status: "available",
    body: "Type grandpa in any terminal and start talking. Slash commands for models, memory, reminders and notes.",
  },
  {
    icon: AppWindow,
    title: "Desktop app",
    status: "available",
    body: "Saved chats, projects, files, memory you can edit, and Grandpa's own voice reading replies aloud.",
  },
  {
    icon: Eye,
    title: "Grandpa Spider",
    status: "experimental",
    body: "A ring on your screen that hears you and works your PC. Being tested on the developer's PC; not in the installer.",
  },
];

const asks = [
  { area: "Help", text: "Explain this error in simple words", note: "Paste it in and get the fix step by step." },
  { area: "Reminders", text: "Remind me at 6 to call amma", note: "Saved on your PC; Grandpa tells you when it is due." },
  { area: "Files", text: "Summarise this PDF", note: "Drop a file into the desktop app and ask about it." },
  { area: "Memory", text: "My favourite colour is teal", note: "Kept on your PC. See and delete every memory." },
  { area: "Writing", text: "Write a polite leave mail for tomorrow", note: "A draft to copy. Nothing is sent for you." },
  { area: "Thanglish", text: "Indha code-a explain pannu", note: "English, Tamil and Thanglish." },
];

const privacy = [
  { icon: Cpu, title: "The AI runs on your PC", body: "Chat, speech recognition and voices run on your own computer. Sign in once; after that it works offline." },
  { icon: Lock, title: "Nothing sent to us", body: "No telemetry. Web search runs only when you ask, and cloud models need your own key." },
  { icon: MessageSquareText, title: "Talks, never touches", body: "The terminal and the app only chat. They do not open apps, delete files or click anything." },
  { icon: BrainCircuit, title: "Memory you control", body: "Everything Grandpa remembers is listed in the app, ready to edit or forget." },
];

export default function Home() {
  return (
    <>
      <section className="relative isolate overflow-hidden">
        <div aria-hidden className="hero-grid absolute inset-0 -z-10" />
        <div aria-hidden className="hero-glow absolute inset-0 -z-10" />
        <div className="mx-auto grid min-h-[86vh] max-w-6xl items-center gap-12 px-5 pb-20 pt-14 md:pt-20 lg:grid-cols-[0.95fr_1.05fr]">
        <div>
          <p className="mb-5 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <StatusPill status={release.published ? "available" : "planned"} />
            {release.published ? "For Windows 10 and 11" : `First public release ${release.plannedDate}, for Windows 10 and 11`}
          </p>
          <h1 className="text-5xl font-semibold leading-[1.02] tracking-[-0.045em] md:text-[4.4rem]">
            An AI assistant that lives on your&nbsp;PC.
          </h1>
          <p className="mt-6 max-w-xl text-lg text-muted-foreground">
            Grandpa runs its AI models on your own computer. Talk to it in the terminal or the desktop app, in
            English, Tamil or Thanglish. It is free, and your chats stay on your machine.
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            <DownloadButton />
            <Link
              href="/chat/"
              className="inline-flex items-center gap-2 rounded-full border border-border-strong bg-card text-ink transition-colors hover:border-primary hover:text-primary px-5 py-3 font-medium"
            >
              Use it in your browser <ArrowRight className="size-4" aria-hidden />
            </Link>
          </div>
          <p className="mt-4 text-sm text-muted-foreground">
            Sign in and chat in your browser. The model runs on your own device; your messages are not sent to a server.
          </p>
        </div>
        <HeroStage />
        </div>
      </section>

      <section id="demo" className="mx-auto max-w-6xl px-5 py-20">
        <h2 className="max-w-2xl text-3xl font-medium md:text-4xl">See it work, start to finish</h2>
        <p className="mt-4 max-w-2xl text-muted-foreground">
          Download, install, then chat in the terminal and the desktop app. Recorded on a laptop with no
          graphics card; slow waits are sped up and marked.
        </p>
        <video
          className="mt-10 aspect-video w-full rounded-xl border bg-card shadow-sm"
          src={asset("/media/grandpa-demo.mp4")}
          poster={asset("/media/grandpa-demo-poster.jpg")}
          controls
          preload="none"
          playsInline
        >
          <a href={asset("/media/grandpa-demo.mp4")}>Watch the Grandpa demo video</a>
        </video>
      </section>

      <section className="border-y bg-card/40">
        <div className="mx-auto max-w-6xl px-5 py-20">
          <h2 className="max-w-2xl text-3xl font-medium md:text-4xl">Two ways in today, one more being tested</h2>
          <p className="mt-4 max-w-2xl text-muted-foreground">
            The terminal and the desktop app share the same brain and the same memory.
          </p>
          <div className="mt-12 grid gap-px overflow-hidden rounded-xl border bg-border md:grid-cols-3">
            {waysIn.map((w) => (
              <article key={w.title} className="flex flex-col gap-4 bg-background p-7">
                <div className="flex items-center justify-between">
                  <w.icon className="size-6 text-primary" aria-hidden />
                  <StatusPill status={w.status} />
                </div>
                <h3 className="text-2xl font-medium">{w.title}</h3>
                <p className="text-muted-foreground">{w.body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 py-24">
        <div className="grid gap-12 lg:grid-cols-[0.8fr_1.2fr]">
          <div>
            <h2 className="text-3xl font-medium md:text-4xl">Say it the way you would say it</h2>
            <p className="mt-4 text-muted-foreground">
              Type it, or use the microphone in the app. Replies can be read out in Grandpa&apos;s own voice.
            </p>
            <p className="mt-6 flex items-center gap-2 text-sm text-muted-foreground">
              <Mic className="size-4" aria-hidden /> Talking by microphone: <StatusPill status="beta" />
            </p>
          </div>
          <ul className="divide-y rounded-xl border">
            {asks.map((a) => (
              <li key={a.text} className="grid gap-1 px-6 py-5 sm:grid-cols-[7rem_1fr] sm:gap-6">
                <span className="text-sm text-muted-foreground">{a.area}</span>
                <span>
                  <span className="block font-medium">&ldquo;{a.text}&rdquo;</span>
                  <span className="text-sm text-muted-foreground">{a.note}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="border-y bg-card/40">
        <div className="mx-auto max-w-6xl px-5 py-24">
          <h2 className="max-w-2xl text-3xl font-medium md:text-4xl">Your words stay on your computer</h2>
          <div className="mt-12 grid gap-10 sm:grid-cols-2 lg:grid-cols-4">
            {privacy.map((p) => (
              <div key={p.title}>
                <p.icon className="mb-4 size-6 text-gold" aria-hidden />
                <h3 className="font-sans text-lg font-semibold tracking-normal">{p.title}</h3>
                <p className="mt-2 text-muted-foreground">{p.body}</p>
              </div>
            ))}
          </div>
          <Link href="/privacy/" className="mt-10 inline-flex items-center gap-1.5 text-primary hover:underline">
            Privacy details <ArrowRight className="size-4" aria-hidden />
          </Link>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 py-24">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div>
            <h2 className="text-3xl font-medium md:text-4xl">The Odin models</h2>
            <p className="mt-4 max-w-2xl text-muted-foreground">
              Open AI models set up for Grandpa with its own instructions, tools and memory. Setup picks the one that
              fits your PC; switch any time.
            </p>
          </div>
          <Link href="/models/" className="inline-flex items-center gap-1.5 text-primary hover:underline">
            Compare all models <ArrowRight className="size-4" aria-hidden />
          </Link>
        </div>
        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {models.map((m) => (
            <Link
              key={m.id}
              href={`/models/${m.id}/`}
              className="group card-lift flex flex-col rounded-xl border bg-card p-6"
            >
              <span className="text-sm text-muted-foreground">{m.role}</span>
              <span className="mt-1 font-display text-2xl">{m.name}</span>
              <span className="mt-2 text-muted-foreground">{m.tagline}</span>
              <dl className="mt-6 grid grid-cols-3 gap-2 border-t pt-5 text-sm">
                <div>
                  <dt className="text-muted-foreground">Download</dt>
                  <dd className="mt-1 font-medium">{m.diskGB.toFixed(1)} GB</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Speed</dt>
                  <dd className="mt-1 font-medium">{m.speed.tokensPerSecond} tok/s</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Memory</dt>
                  <dd className="mt-1 font-medium">{m.hardware.ram.split(",")[0]}</dd>
                </div>
              </dl>
            </Link>
          ))}
        </div>
        <p className="mt-5 text-sm text-muted-foreground">Speeds measured on {testLaptop}.</p>
      </section>

      <section className="border-y bg-card/40">
        <div className="mx-auto max-w-6xl px-5 py-24">
          <h2 className="text-3xl font-medium md:text-4xl">Up and talking in three steps</h2>
          <ol className="mt-12 grid gap-8 md:grid-cols-3">
            {[
              { t: "Run the installer", b: `One ${release.installerSizeMB} MB file. It sets up the terminal, the desktop app, Grandpa's voices and the Odin Engine.`, i: HardDrive },
              { t: "Setup picks your model", b: "It checks your memory and processor and downloads the Odin model that runs well on them.", i: Cpu },
              { t: "Say hello", b: "Type grandpa in a terminal, or open Grandpa from the Start menu.", i: MessageSquareText },
            ].map((s, n) => (
              <li key={s.t} className="relative rounded-xl border bg-background p-6">
                <span className="font-display text-4xl text-primary/70">{n + 1}</span>
                <h3 className="mt-3 font-sans text-lg font-semibold tracking-normal">{s.t}</h3>
                <p className="mt-2 text-muted-foreground">{s.b}</p>
              </li>
            ))}
          </ol>
          <p className="mt-8 max-w-3xl text-sm text-muted-foreground">
            The first install downloads the Odin Engine (about 1.8 GB), Grandpa&apos;s voices (0.2 GB) and one model
            (0.4 to 4.9 GB). Use Wi-Fi if you can.
          </p>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-6 px-5 py-24 md:grid-cols-3">
        <div className="rounded-xl border p-7 md:col-span-2">
          <p className="text-sm text-muted-foreground">Latest release</p>
          <h2 className="mt-2 text-3xl font-medium">Grandpa {release.version}</h2>
          <p className="mt-3 text-muted-foreground">
            Out on {release.plannedDate}. Chat in the terminal and the desktop app, reminders that arrive when the app is closed,
            Grandpa&apos;s own voice, notes and memory, and web search with sources.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <DownloadButton />
            <Link href="/releases/" className="inline-flex items-center gap-2 rounded-full border border-border-strong bg-card text-ink transition-colors hover:border-primary hover:text-primary px-5 py-3">
              Release notes
            </Link>
          </div>
        </div>
        <div className="flex flex-col gap-3 rounded-xl border p-7">
          <p className="text-sm text-muted-foreground">Learn and get help</p>
          <Link href="/docs/getting-started/" className="hover:text-primary">Getting started</Link>
          <Link href="/docs/commands/" className="hover:text-primary">Terminal commands</Link>
          <Link href="/docs/troubleshooting/" className="hover:text-primary">Troubleshooting</Link>
          <a href={site.repo} className="hover:text-primary" rel="noopener">Grandpa on GitHub</a>
        </div>
      </section>
    </>
  );
}
