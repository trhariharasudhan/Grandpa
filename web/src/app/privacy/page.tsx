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
          <p className="text-sm text-muted-foreground">Last updated 2 January 2027.</p>
          <h2>What stays on your PC</h2>
          <ul>
            <li>Your chats, projects, files you add, and everything Grandpa remembers about you. They are stored in your Windows user folder (<code>%USERPROFILE%\.grandpa</code>) and are never sent to us.</li>
            <li>The AI models. Grandpa&apos;s answers are made by models running on your computer.</li>
            <li>Speech. Your voice is turned into text on your PC, and Grandpa&apos;s replies are spoken on your PC.</li>
          </ul>
          <p>Grandpa does not report what you say, what you do in it, or which days you use it. Your account notes only when you last used Grandpa online; everything it holds is listed below.</p>
          <h2>When Grandpa goes online</h2>
          <ul>
            <li><strong>Installing and setup.</strong> Grandpa, the Odin Engine, the models and the voices are downloaded from GitHub and Hugging Face. Those sites see your IP address, as with any download.</li>
            <li><strong>Web search, only when you ask.</strong> The search words are sent to web search engines. Ordinary chats are never searched.</li>
            <li><strong>Checking for a new version.</strong> The app reads a small version file from this website.</li>
            <li><strong>Your Grandpa account.</strong> Grandpa on the web, the Windows desktop app and the terminal need an account (sign in once on each PC; Grandpa then works offline). What it holds is listed in the next section.</li>
            <li><strong>Help and feedback, only when you send it.</strong> Your message, its kind, your email if you add it, and, unless you leave them out, your Grandpa and Windows versions.</li>
            <li><strong>Optional online services.</strong> Cloud AI models and other online services work only if you turn them on with your own key or sign-in. What you send to them goes to that service under its own terms.</li>
          </ul>
          <h2>What your account holds</h2>
          <p>Kept with our account provider, Supabase:</p>
          <ul>
            <li>Your email address, your name and your plan. If you sign in with Google or GitHub, they tell us your email and name.</li>
            <li>When you joined, and when you last used Grandpa while it was online. Each use replaces the one before; we do not keep a list of the days you used it. This is how we count how many people use Grandpa.</li>
            <li>Each Windows download you make while signed in: the version, the date, and whether it was the installer or PowerShell.</li>
            <li>Whether you want an email when a new version is out. It is off until you tick it, and you can untick it in the download panel. We also note when you chose it and when your welcome email was sent.</li>
          </ul>
          <p>Your chats, files and memories are not in your account. Your one welcome email is sent through Brevo, which receives your email address and name to deliver it.</p>
          <h2>This website</h2>
          <p>
            No third-party analytics, no ads and no trackers. We count visits ourselves: each visit stores the page, a
            random number your browser keeps for this site, the site that linked you here, and broad names for your
            browser, system, device kind and language (for example &ldquo;Chrome&rdquo;, &ldquo;Windows&rdquo;,
            &ldquo;desktop&rdquo;). No cookie and no IP address. With &ldquo;Do Not Track&rdquo; on in your browser, visits are not counted. The light or dark choice is kept in your browser. In Grandpa on the web your
            browser keeps your sign-in and your saved chats in its own storage, downloads the Odin model from Hugging
            Face and runs it locally; your messages are not sent anywhere. Signing out does not remove those saved chats from
            the browser: delete them in the chat list first if you share the computer.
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
