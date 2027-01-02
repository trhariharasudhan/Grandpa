"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";

export function CopyButton({ text, label = "Copy", className = "" }: { text: string; label?: string; className?: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      onClick={() =>
        navigator.clipboard?.writeText(text).then(() => {
          setDone(true);
          setTimeout(() => setDone(false), 1600);
        })
      }
      className={`items-center gap-1.5 text-xs ${className}`}
    >
      {done ? <Check className="size-3.5" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
      {done ? "Copied" : label}
    </button>
  );
}

export function CopyCommand({ command }: { command: string }) {
  return (
    <div className="flex items-center gap-2 rounded-lg bg-terminal p-2 pl-4 font-mono text-sm text-[#e5e7eb]">
      <code className="flex-1 overflow-x-auto whitespace-nowrap py-1">{command}</code>
      <CopyButton text={command} className="inline-flex rounded-md px-3 py-1.5 text-white/70 hover:bg-white/10 hover:text-white" />
    </div>
  );
}
