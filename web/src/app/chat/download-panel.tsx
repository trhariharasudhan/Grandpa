"use client";

import { useEffect, useState } from "react";
import { Download, X, LoaderCircle, Check } from "lucide-react";
import { supabase } from "@/lib/supabase";
import { release, site } from "@/lib/site";
import { CopyCommand } from "@/components/copy-command";

// The Windows download, for signed-in users only: each download is recorded
// against the account (public.downloads), and the user can choose to get an
// email when a new version is out (profiles.updates_opt_in, off until ticked).
export function DownloadPanel({ email, onClose }: { email: string; onClose: () => void }) {
  const [optIn, setOptIn] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);
  const [note, setNote] = useState("");

  useEffect(() => {
    let alive = true;
    supabase()
      .rpc("my_updates_opt_in")
      .then(({ data }) => alive && setOptIn(Boolean(data)), () => alive && setOptIn(false));
    return () => {
      alive = false;
    };
  }, []);

  async function changeOptIn(next: boolean) {
    setSaving(true);
    const { error } = await supabase().rpc("set_updates_opt_in", { opt_in: next });
    setSaving(false);
    if (error) {
      setNote("Could not save that choice. Try again.");
      return;
    }
    setOptIn(next);
    setNote(next ? `We will email ${email} when a new version is out.` : "No update emails.");
  }

  async function record(method: "installer" | "powershell") {
    await supabase().from("downloads").insert({ version: release.version, method });
  }

  async function download() {
    await record("installer").catch(() => {});
    // The installer lives on GitHub releases, outside this site.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign(`${site.releases}/latest/download/${release.installerName}`);
  }

  return (
    <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-black/50 p-4 md:p-10" role="dialog" aria-modal="true" aria-label="Get Grandpa for Windows" onClick={(e) => e.target === e.currentTarget && onClose()} onKeyDown={(e) => e.key === "Escape" && onClose()} tabIndex={-1}>
      <div className="w-full max-w-xl rounded-[24px] border border-border bg-card-solid p-6 shadow-2xl md:p-8">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="font-display text-2xl font-semibold text-ink">Get Grandpa for Windows</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Version {release.version}, {release.os}, about {release.installerSizeMB} MB. The models download during setup.
            </p>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-2 text-muted-foreground hover:text-ink" aria-label="Close">
            <X className="size-5" />
          </button>
        </div>

        <label className="mt-6 flex cursor-pointer items-start gap-3 rounded-[18px] border border-border bg-background/50 p-4">
          <input
            type="checkbox"
            className="mt-1 size-4 accent-[var(--violet)]"
            checked={Boolean(optIn)}
            disabled={optIn === null || saving}
            onChange={(e) => changeOptIn(e.target.checked)}
          />
          <span className="text-sm">
            <span className="block text-ink">Email me when a new version of Grandpa is out</span>
            <span className="block text-muted-foreground">
              Sent to {email}. Only release news, about once a month at most. Untick any time.
            </span>
          </span>
        </label>
        {note && (
          <p role="status" className="mt-2 flex items-center gap-1.5 text-sm text-muted-foreground">
            <Check className="size-4 text-primary" aria-hidden /> {note}
          </p>
        )}

        {release.published ? (
          <>
            <button
              type="button"
              onClick={download}
              className="mt-6 inline-flex h-11 items-center gap-2 rounded-full bg-btn px-6 font-medium text-btn-ink transition-colors hover:bg-violet hover:text-white"
            >
              <Download className="size-4" aria-hidden /> Download {release.installerName}
            </button>
            <p className="mt-6 text-sm text-muted-foreground">Or install from PowerShell:</p>
            <div className="mt-2" onClickCapture={() => record("powershell").catch(() => {})}>
              <CopyCommand command={site.installCommand} />
            </div>
          </>
        ) : (
          <div className="mt-6 flex items-center gap-3 rounded-[18px] border border-border p-4 text-sm text-foreground">
            {optIn === null ? <LoaderCircle className="size-4 animate-spin text-primary" aria-hidden /> : <Download className="size-4 text-primary" aria-hidden />}
            The first release comes out on {release.plannedDate}. Tick the box above and we will email you the day it is ready.
          </div>
        )}
      </div>
    </div>
  );
}
