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
          <p className="text-sm text-muted-foreground">Last updated 26 December 2026.</p>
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
            <li><strong>Optional sign-in.</strong> Signing in to a Grandpa account is optional. If you sign in, your email address and plan are stored by our account provider (Supabase). Your chats are not.</li>
            <li><strong>Optional online services.</strong> Cloud AI models and other online services work only if you turn them on with your own key or sign-in. What you send to them goes to that service under its own terms.</li>
          </ul>
          <h2>This website</h2>
          <p>
            No cookies, no analytics, no trackers. The light or dark choice is kept in your browser. On the Try page your
            browser downloads Odin Mini from Hugging Face and runs it locally; your messages are not sent anywhere.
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
