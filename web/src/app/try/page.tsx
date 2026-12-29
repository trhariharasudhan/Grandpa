import type { Metadata } from "next";
import Link from "next/link";

// The old Try page moved into the web app at /chat/.
export const metadata: Metadata = {
  title: "Grandpa on the web",
  robots: { index: false },
  alternates: { canonical: "/chat/" },
};

export default function TryPage() {
  return (
    <div className="mx-auto max-w-3xl px-5 py-24">
      <meta httpEquiv="refresh" content="0;url=/Grandpa/chat/" />
      <p>
        Grandpa on the web has moved: <Link href="/chat/" className="text-primary underline">open it here</Link>.
      </p>
    </div>
  );
}
