"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";

export function CopyCommand({ command }: { command: string }) {
  const [done, setDone] = useState(false);
  return (
    <div className="flex items-center gap-2 rounded-lg bg-terminal p-2 pl-4 font-mono text-sm text-[#e5e7eb]">
      <code className="flex-1 overflow-x-auto whitespace-nowrap py-1">{command}</code>
      <button
        type="button"
        onClick={() =>
          navigator.clipboard?.writeText(command).then(() => {
            setDone(true);
            setTimeout(() => setDone(false), 1600);
          })
        }
        className="inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs text-white/70 hover:bg-white/10 hover:text-white"
      >
        {done ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
        {done ? "Copied" : "Copy"}
      </button>
    </div>
  );
}
