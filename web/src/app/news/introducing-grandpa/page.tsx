import type { Metadata } from "next";
import Link from "next/link";
import { Prose } from "@/components/prose";
import { DownloadButton } from "@/components/download-button";
import { qualityTest, testLaptop } from "@/content/models";

export const metadata: Metadata = {
  title: "Introducing Grandpa",
  description: "An AI assistant that lives on your Windows PC. Free to chat, private by design, and at home in English, Tamil and Thanglish.",
  alternates: { canonical: "/news/introducing-grandpa/" },
  openGraph: { type: "article", title: "Introducing Grandpa" },
};

export default function Intro() {
  return (
    <article className="mx-auto max-w-6xl px-5 pt-16">
      <p className="text-sm text-muted-foreground">
        <Link href="/news/" className="hover:text-foreground">News</Link> / Product announcement / January 2027
      </p>
      <h1 className="mt-4 max-w-3xl text-5xl font-medium leading-[1.05] md:text-6xl">Introducing Grandpa</h1>
      <p className="mt-6 max-w-2xl text-xl text-muted-foreground">
        An AI assistant that lives on your Windows PC. Free to chat, private by design, and at home in English, Tamil
        and Thanglish.
      </p>
      <div className="mt-8 flex flex-wrap gap-3">
        <DownloadButton />
        <Link href="/chat/" className="rounded-full border border-border-strong bg-card text-ink transition-colors hover:border-primary hover:text-primary px-5 py-3 font-medium">Use it in your browser</Link>
      </div>
      <Prose className="mt-14">
        <h2>Why we built it</h2>
        <p>
          Most AI assistants live on someone else&apos;s server. Every question, every file and every half-finished
          thought goes there first. Many people would rather keep those on their own computer, and many talk the way
          people talk at home: a sentence in English, the next one in Tamil.
        </p>
        <p>
          Grandpa was started by Hari Hara Sudhan, a technical support engineer who wanted an assistant that runs on an
          ordinary laptop, answers without the internet, and understands Thanglish without being told to. It grew into
          a terminal chat, a desktop app, its own voice and its own Odin models.
        </p>
        <h2>What you can do today</h2>
        <ul>
          <li><strong>Ask anything.</strong> Explain an error, plan a week, draft a leave mail. Answers come from a model on your own PC.</li>
          <li><strong>Reminders and memory.</strong> &ldquo;Remind me at 6 to call amma.&rdquo; Every memory is listed, ready to edit or forget.</li>
          <li><strong>Your files.</strong> Drop a PDF or a document into the app and ask about it. It is read on your machine.</li>
          <li><strong>Voice.</strong> Replies read out in Grandpa&apos;s own voice; talking by microphone is in beta.</li>
        </ul>
        <h2>Made for an ordinary laptop</h2>
        <p>
          Grandpa thinks with three Odin models, from 0.4 GB to 4.9 GB. Setup checks your memory and processor and picks
          the one that runs well on them, so it works on a laptop without a graphics card. On our test laptop ({testLaptop}),
          Odin Fast got {qualityTest.rows[0].grandpa} of 50 school maths problems and {qualityTest.rows[1].grandpa} of 20
          Thanglish and Tamil questions. <Link href="/models/">How we measured</Link>.
        </p>
        <h2>Private by design</h2>
        <p>
          Chat, speech recognition and the voices run on your PC. Nothing from your chats is sent to us. Grandpa goes
          online for your one sign-in on each PC, a check for new versions, and what you ask for, such as a web search. The terminal and the app
          only talk: they cannot open, change or delete anything on your computer. <Link href="/privacy/">Privacy details</Link>.
        </p>
        <h2>What comes next</h2>
        <p>
          Grandpa Spider is a small ring on your screen that hears you, sees your screen and works your PC by voice. It
          is being tested now and asks before anything risky. After that comes an Odin model fine-tuned by us for
          Grandpa.
        </p>
      </Prose>
    </article>
  );
}
