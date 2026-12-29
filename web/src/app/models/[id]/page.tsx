import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { models, getModel, testLaptop } from "@/content/models";
import { StatusPill } from "@/components/status-pill";

export const dynamicParams = false;

export function generateStaticParams() {
  return models.map((m) => ({ id: m.id }));
}

export async function generateMetadata({ params }: PageProps<"/models/[id]">): Promise<Metadata> {
  const { id } = await params;
  const m = getModel(id);
  if (!m) return {};
  return {
    title: `${m.name} model card`,
    description: `${m.name}: ${m.tagline} ${m.parameters} parameters, ${m.diskGB.toFixed(1)} GB, about ${m.speed.tokensPerSecond} tokens a second on a laptop.`,
    alternates: { canonical: `/models/${m.id}/` },
  };
}

export default async function ModelCard({ params }: PageProps<"/models/[id]">) {
  const { id } = await params;
  const m = getModel(id);
  if (!m) notFound();
  const facts: [string, string][] = [
    ["Name", `${m.name} (${m.id})`],
    ["Version", "Introduced with Grandpa 1.0.1"],
    ["Parameters", m.parameters],
    ["Architecture", m.architecture],
    ["Format", m.format],
    ["Quantization", m.quantization],
    ["Download size", `${m.diskGB.toFixed(2)} GB`],
    ["Context window", m.contextWindow],
    ["Languages", m.languages.join(", ")],
    ["Memory (RAM)", m.hardware.ram],
    ["Processor", m.hardware.cpu],
    ["Disk", m.hardware.disk],
    ["Licence", m.license],
    ["How you get it", "Grandpa's setup downloads and builds it on your PC. There is no separate file to download."],
    ["Checksum", "Checked by the Odin Engine on download. Not published separately."],
  ];
  return (
    <div className="mx-auto max-w-6xl px-5 pt-14">
      <p className="text-sm text-muted-foreground">
        <Link href="/models/" className="hover:text-foreground">Odin models</Link> / {m.name}
      </p>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <h1 className="text-5xl font-medium">{m.name}</h1>
        <StatusPill status="available" />
      </div>
      <p className="mt-4 max-w-2xl text-xl text-muted-foreground">{m.tagline}</p>

      <div className="mt-12 grid gap-10 lg:grid-cols-[1.3fr_1fr]">
        <section>
          <h2 className="text-2xl font-medium">Model card</h2>
          <dl className="mt-5 divide-y rounded-xl border">
            {facts.map(([k, v]) => (
              <div key={k} className="grid gap-1 px-5 py-3.5 sm:grid-cols-[11rem_1fr]">
                <dt className="text-sm text-muted-foreground">{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-4 text-sm text-muted-foreground">{m.baseModelNote}</p>
        </section>
        <div className="space-y-6">
          <section className="rounded-xl border p-6">
            <h2 className="text-xl font-medium">Speed</h2>
            <p className="mt-4 font-display text-5xl">{m.speed.tokensPerSecond}<span className="ml-2 font-sans text-base text-muted-foreground">tokens a second</span></p>
            <p className="mt-2 text-muted-foreground">First start: {m.speed.firstStartSeconds} s</p>
            <p className="mt-4 text-xs text-muted-foreground">{testLaptop}.</p>
          </section>
          <section className="rounded-xl border p-6">
            <h2 className="text-xl font-medium">When setup picks it</h2>
            <p className="mt-3 text-muted-foreground">{m.pickedWhen}</p>
            <p className="mt-3 text-muted-foreground">
              Switch to it with <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-sm">/model {m.id.replace("odin-", "")}</code>.
            </p>
            {m.inBrowser && (
              <Link href="/chat/" className="mt-4 inline-block text-primary hover:underline">Use it in your browser &rarr;</Link>
            )}
          </section>
          <section className="rounded-xl border p-6">
            <h2 className="text-xl font-medium">Known limits</h2>
            <ul className="mt-3 list-disc space-y-2 pl-5 text-muted-foreground">
              {m.limitations.map((l) => <li key={l}>{l}</li>)}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
