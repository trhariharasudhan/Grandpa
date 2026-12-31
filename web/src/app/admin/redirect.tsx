"use client";

import { useEffect } from "react";
import { asset } from "@/lib/site";

export function AdminRedirect() {
  const target = asset("/chat/#usage");
  useEffect(() => {
    window.location.replace(target);
  }, [target]);
  return (
    <main className="mx-auto max-w-xl px-5 py-24 text-center">
      <h1 className="text-2xl font-medium">Opening the usage panel</h1>
      <p className="mt-3 text-muted-foreground">
        Sign in with an admin account, and the panel opens.{" "}
        <a className="underline" href={target}>
          Continue
        </a>
      </p>
    </main>
  );
}
