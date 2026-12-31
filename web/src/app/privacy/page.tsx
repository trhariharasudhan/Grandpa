import type { Metadata } from "next";
import { PageHead } from "@/components/page-head";
import { Prose } from "@/components/prose";
import { site } from "@/lib/site";

export const metadata: Metadata = {
  title: "Privacy",
  description: "What stays on your PC and the few things that go online, and when.",
  alternates: { canonical: "/privacy/" },
};

export default function PrivacyPage() {
  return (
    <>
      <PageHead title="Privacy" lead="Grandpa is built so your conversations stay on your own computer. This page says exactly what stays and the few things that go online, and when." />
      <div className="mx-auto max-w-6xl px-5">
        <Prose>
          <p className="text-sm text-muted-foreground">Last updated 31 December 2026.</p>
          <h2>What stays on your PC</h2>
          <ul>
            <li>Your chats, projects, files you add, and everything Grandpa remembers about you. They are stored in your Windows user folder (<code>%USERPROFILE%\.grandpa</code>) and are never sent to us.</li>
            <li>The AI models. Grandpa&apos;s answers are made by models running on your computer.</li>
            <li>Speech. Your voice is turned into text on your PC, and Grandpa&apos;s replies are spoken on your PC.</li>
          </ul>
          <p>There is no telemetry: Grandpa does not report what you do, how often you use it, or what you say.</p>
          <h2>When Grandpa goes online</h2>
          <ul>
            <li><strong>Installing and setup.</strong> Grandpa, the Odin Engine, the models and the voices are downloaded from GitHub and Hugging Face. Those sites see your IP address, as with any download.</li>
            <li><strong>Web search, only when you ask.</strong> The search words are sent to web search engines. Ordinary chats are never searched.</li>
            <li><strong>Checking for a new version.</strong> The app reads a small version file from this website.</li>
            <li><strong>Your Grandpa account.</strong> Grandpa on the web, the Windows desktop app and the terminal need an account (sign in once on each PC; Grandpa then works offline). The account stores your email address, your name, your plan and when you last used Grandpa while it was online, with our account provider (Supabase). We also note each day you used Grandpa online (the date only, not the time or how long), so we can count how many people use it. When you create an account we send you one welcome email. If you sign in with Google or GitHub, they tell us your email and name. Your chats are not stored there. Each Windows download you make is recorded with the version and date, and if you tick &ldquo;Email me when a new version is out&rdquo; we send release news to that email (untick it in the download panel to stop).</li>
            <li><strong>Optional online services.</strong> Cloud AI models and other online services work only if you turn them on with your own key or sign-in. What you send to them goes to that service under its own terms.</li>
          </ul>
          <h2>This website</h2>
          <p>
            No third-party analytics, no ads and no trackers. We count visits ourselves: each visit stores the page, a
            random number your browser keeps for this site, the site that linked you here, and broad names for your
            browser, system, device kind and language (for example &ldquo;Chrome&rdquo;, &ldquo;Windows&rdquo;,
            &ldquo;desktop&rdquo;). No cookie and no IP address. With &ldquo;Do Not Track&rdquo; on in your browser, visits are not counted. The light or dark choice is kept in your browser. In Grandpa on the web your
            browser keeps your sign-in and your saved chats in its own storage, downloads the Odin model from Hugging
            Face and runs it locally; your messages are not sent anywhere.
            The site is hosted on GitHub Pages, which keeps its own server logs.
          </p>
          <h2>Deleting your data</h2>
          <p>
            Every memory is listed in the app, where you can edit or forget it. Deleting a chat removes it from your PC.
            Uninstalling Grandpa keeps your data folder unless you choose to delete it.
          </p>
          <h2>Children</h2>
          <p>Grandpa is not designed for children under 13.</p>
          <h2>Changes and contact</h2>
          <p>
            If this page changes, the date above changes with it. Questions: <a href={site.issues}>open an issue</a> or use
            the <a href={site.tridentContact}>Trident contact page</a>.
          </p>
        </Prose>
      </div>
    </>
  );
}
