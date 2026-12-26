import type { Metadata } from "next";
import Link from "next/link";
import { PageHead } from "@/components/page-head";
import { Prose } from "@/components/prose";

export const metadata: Metadata = {
  title: "Terms",
  description: "The terms for using Grandpa, the same ones you agree to in the installer.",
  alternates: { canonical: "/terms/" },
};

export default function TermsPage() {
  return (
    <>
      <PageHead title="Terms" lead="The short version: use Grandpa on your own computers, for personal or work use. Chat is free. Check important answers yourself." />
      <div className="mx-auto max-w-6xl px-5">
        <Prose>
          <p className="text-sm text-muted-foreground">Last updated 25 December 2026. These are the same terms you agree to in the installer.</p>
          <h2>1. What you may do</h2>
          <p>You may install Grandpa on your own computers and use it for personal or work purposes. Chat in the terminal and in the desktop app is free.</p>
          <h2>2. Paid features</h2>
          <p>Some features need a paid plan once they are released, and may be used only with a valid plan. Features marked &ldquo;in testing&rdquo; may change or be removed.</p>
          <h2>3. What you may not do</h2>
          <p>You may not sell, rent or redistribute Grandpa, decompile or reverse engineer it, or remove or get around any plan check, except where the law expressly allows it.</p>
          <h2>4. Your data stays on your computer</h2>
          <p>Grandpa runs its AI models on your own PC. Your chats, files and memories are stored on your computer and are not sent to us. See <Link href="/privacy/">Privacy</Link> for the few things that go online.</p>
          <h2>5. AI can be wrong</h2>
          <p>Grandpa&apos;s answers come from AI models and can be incorrect or incomplete. Check important information yourself. Grandpa asks before risky actions, but you are responsible for what you approve.</p>
          <h2>6. Open-source parts</h2>
          <p>Grandpa includes and downloads open-source software and AI models that keep their own licences. They are listed in the NOTICE file installed with Grandpa.</p>
          <h2>7. No warranty</h2>
          <p>Grandpa is provided &ldquo;as is&rdquo;, without warranty of any kind. To the extent the law allows, the owner is not liable for any damages arising from its use.</p>
          <h2>8. Changes</h2>
          <p>These terms may be updated with new versions of Grandpa. The version that comes with the copy you install applies to it.</p>
          <p>Copyright 2025-2026 Hari Hara Sudhan (Trident). All rights reserved.</p>
        </Prose>
      </div>
    </>
  );
}
