import type { Metadata } from "next";
import Link from "next/link";
import { PageHead } from "@/components/page-head";
import { Prose } from "@/components/prose";
import { site } from "@/lib/site";

export const metadata: Metadata = {
  title: "Security",
  description: "What runs where, what Grandpa checks for you, and how to report a security problem.",
  alternates: { canonical: "/security/" },
};

export default function SecurityPage() {
  return (
    <>
      <PageHead title="How Grandpa keeps your PC and data safe" lead="What runs where, what we check, and how to tell us about a problem." />
      <div className="mx-auto max-w-6xl px-5">
        <Prose>
          <h2>What runs on your PC</h2>
          <p>
            The Odin models, your chats, memory, notes, reminders and voice all run and stay on your computer, in your user
            folder. Grandpa does not send your chats to us.
          </p>
          <h2>What goes online</h2>
          <ul>
            <li>A web search you ask for: the search words go to the search service.</li>
            <li>Downloads during setup: Grandpa, the Odin Engine, the model and the voices.</li>
            <li>A small version check on this website.</li>
            <li>Your account: signing in, when you last used Grandpa online, and your downloads. This website also counts visits. <Link href="/privacy/">The full list</Link>.</li>
            <li>In the web app, your browser downloads the Odin model you pick. Your messages stay in the browser.</li>
          </ul>
          <h2>What we check for you</h2>
          <ul>
            <li>The one-line installer checks the installer&apos;s SHA-256 checksum before running it.</li>
            <li>The installer runs the Odin Engine only if its file is validly signed by its maker.</li>
            <li>Word, PowerPoint and Excel files with hidden tricks inside (entity attacks, oversized parts) are refused before Grandpa reads them.</li>
            <li>An answer that tells you to switch off a security check (for example SSL checks or the firewall) gets a safety note with the safer way.</li>
          </ul>
          <h2>What chat can and cannot do</h2>
          <p>
            The terminal and the desktop app only chat. They cannot open, change or delete anything on your PC, even if an
            answer or a web page says so.
          </p>
          <h2>How we build it</h2>
          <ul>
            <li>Every change runs automatic checks for known-vulnerable packages, risky code patterns and leaked secrets.</li>
            <li>GitHub secret scanning, push protection and Dependabot alerts are on.</li>
            <li>This website has a Content Security Policy that allows only its own scripts.</li>
          </ul>
          <h2>What we do not claim</h2>
          <p>
            Grandpa has no security certification. Your data folder is protected by your Windows account, not by extra
            encryption from Grandpa. Cloud API keys you add are kept in your Windows user environment variables, not in Grandpa&apos;s files.
          </p>
          <h2>Report a security problem</h2>
          <p>
            Please do not post security problems in public. <a href={site.securityReport}>Open a private report on GitHub</a>{" "}
            with what you found and how to reproduce it. We will answer and fix it as fast as we can.
          </p>
          <p className="text-sm text-muted-foreground">Last updated 2 January 2027.</p>
        </Prose>
      </div>
    </>
  );
}
