import type { Metadata } from "next";
import { PageHead } from "@/components/page-head";
import { StatusPill } from "@/components/status-pill";
import { Playground } from "./playground";

export const metadata: Metadata = {
  title: "Try Grandpa in your browser",
  description: "Chat with Odin Mini in your web browser. The model runs on your own device; nothing you type is sent to a server.",
  alternates: { canonical: "/try/" },
};

export default function TryPage() {
  return (
    <>
      <PageHead
        title="Try Grandpa in your browser"
        lead="Odin Mini, the smallest Odin model, running on your own device. No account, no server: what you type stays in this tab."
      >
        <div className="mt-5"><StatusPill status="beta" /></div>
      </PageHead>
      <Playground />
    </>
  );
}
