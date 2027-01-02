import type { Metadata } from "next";
import Link from "next/link";
import { PageHead } from "@/components/page-head";
import { models, qualityTest, testLaptop } from "@/content/models";

export const metadata: Metadata = {
  title: "Odin models",
  description: "Grandpa's three Odin models: size, speed, memory needed and what each is good for, measured on a real laptop.",
  alternates: { canonical: "/models/" },
};

const rows: { label: string; get: (m: (typeof models)[number]) => string }[] = [
  { label: "Good for", get: (m) => m.goodFor },
  { label: "Parameters", get: (m) => m.parameters },
  { label: "Download", get: (m) => `${m.diskGB.toFixed(2)} GB` },
  { label: "Quantization", get: (m) => m.quantization },
  { label: "Context window", get: (m) => m.contextWindow },
  { label: "Reply speed*", get: (m) => `about ${m.speed.tokensPerSecond} tokens a second` },
  { label: "First start*", get: (m) => `${m.speed.firstStartSeconds} s` },
  { label: "Memory (RAM)", get: (m) => m.hardware.ram },
  { label: "Languages", get: (m) => m.languages.join(", ") },
  { label: "Licence", get: (m) => m.license },
  { label: "In the browser", get: (m) => (m.inBrowser ? "Yes, in the web app" : "No, Windows app only") },
];

export default function ModelsPage() {
  return (
    <>
      <PageHead
        title="The Odin models"
        lead="Grandpa thinks with three Odin models. Each is an open AI model set up for Grandpa with its own instructions, tools and memory. Setup picks the one that fits your PC; switch any time."
      />
      <div className="mx-auto max-w-6xl px-5">
        <div className="overflow-x-auto rounded-xl border">
          <table className="w-full min-w-[46rem] text-sm">
            <thead>
              <tr className="border-b bg-card/60">
                <th className="w-44 p-4 text-left font-medium text-muted-foreground">Model</th>
                {models.map((m) => (
                  <th key={m.id} className="p-4 text-left">
                    <Link href={`/models/${m.id}/`} className="font-display text-xl font-medium hover:text-primary">
                      {m.name}
                    </Link>
                    <span className="block text-xs font-normal text-muted-foreground">{m.role}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.label} className="border-b last:border-0">
                  <th scope="row" className="p-4 text-left font-medium text-muted-foreground">{r.label}</th>
                  {models.map((m) => (
                    <td key={m.id} className="p-4 align-top">{r.get(m)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-4 text-sm text-muted-foreground">
          *Measured on {testLaptop}. Each model answered the same question three times; speed is the average of the
          warm runs. About 7 tokens a second is close to reading speed. A graphics card makes every model much faster.
        </p>

        <section className="mt-20">
          <h2 className="text-3xl font-medium">What Grandpa&apos;s setup adds</h2>
          <p className="mt-3 max-w-2xl text-muted-foreground">{qualityTest.note}</p>
          <div className="mt-8 overflow-x-auto rounded-xl border">
            <table className="w-full min-w-[34rem] text-sm">
              <thead>
                <tr className="border-b bg-card/60 text-left">
                  <th className="p-4 font-medium text-muted-foreground">Test</th>
                  <th className="p-4 font-medium">Odin Fast</th>
                  <th className="p-4 font-medium text-muted-foreground">Same open model, plain</th>
                </tr>
              </thead>
              <tbody>
                {qualityTest.rows.map((r) => (
                  <tr key={r.task} className="border-b last:border-0">
                    <td className="p-4">{r.task}</td>
                    <td className="p-4 font-medium">{r.grandpa}</td>
                    <td className="p-4 text-muted-foreground">{r.plain}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-4 text-sm text-muted-foreground">
            Run on {qualityTest.date} on the test laptop, on battery, every model at temperature 0 with the same 8K
            context. Comparisons with other models of the same size are next.
          </p>
        </section>

        <section className="mt-20 grid gap-6 md:grid-cols-2">
          <div className="rounded-xl border p-7">
            <h2 className="text-2xl font-medium">How setup chooses</h2>
            <p className="mt-3 text-muted-foreground">
              Under 12 GB of memory: Odin Mini. 12 to 24 GB: Odin Fast. More: Odin Brain. With a graphics card, its
              memory decides instead: 8 GB or more gets Odin Brain, 4 GB or more gets Odin Fast, less gets Odin Mini.
            </p>
          </div>
          <div className="rounded-xl border p-7">
            <h2 className="text-2xl font-medium">Our own model</h2>
            <p className="mt-3 text-muted-foreground">
              The Odin models today are open models we set up, not models we trained. An Odin model fine-tuned by us is
              next on the roadmap, after the first release.
            </p>
          </div>
        </section>
      </div>
    </>
  );
}
