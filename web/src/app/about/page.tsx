import type { Metadata } from "next";
import { PageHead } from "@/components/page-head";
import { Prose } from "@/components/prose";
import { site } from "@/lib/site";

export const metadata: Metadata = {
  title: "About",
  description: "Why Grandpa exists, what it stands for, and who makes it.",
  alternates: { canonical: "/about/" },
};

export default function AboutPage() {
  return (
    <>
      <PageHead title="An assistant you own, on the computer you own" lead="Grandpa started with one question: why should a personal assistant send your life to someone else's server?" />
      <div className="mx-auto max-w-6xl px-5">
        <Prose>
          <h2>What we believe</h2>
          <ul>
            <li><strong>Local first.</strong> The AI runs on your PC. The internet is used only when you ask for something online.</li>
            <li><strong>You stay in control.</strong> You can see and delete everything Grandpa remembers. Nothing risky happens without a clear yes.</li>
            <li><strong>Honest about what works.</strong> Every feature on this site carries its real status. If it is in testing, we say so.</li>
            <li><strong>Your language.</strong> English, Tamil and Thanglish from the start.</li>
          </ul>
          <h2>The name</h2>
          <p>
            Grandpa stands for <em>Generative Reasoning Autonomous Native Digital Personal Agent</em>: someone patient who
            knows you, remembers what matters and helps without fuss. Its models are the Odin family.
          </p>
          <h2>Who makes it</h2>
          <p>
            Grandpa is built by <a href={site.makerUrl}>{site.maker}</a> under <a href={site.trident}>Trident</a>, which also
            builds websites, software and AI tools for local businesses.
          </p>
          <h2>Contact</h2>
          <p>
            For problems with Grandpa, <a href={site.newIssue}>open an issue on GitHub</a>. For anything else, use the{" "}
            <a href={site.tridentContact}>Trident contact page</a>.
          </p>
        </Prose>
      </div>
    </>
  );
}
