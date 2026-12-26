import { cn } from "@/lib/utils";
import { type Status, statusHelp, statusLabel } from "@/content/status";

const tone: Record<Status, string> = {
  available: "border-success/40 text-success",
  beta: "border-primary/50 text-primary",
  experimental: "border-gold/45 text-gold",
  planned: "border-border text-muted-foreground",
  unavailable: "border-border text-muted-foreground line-through",
};

export function StatusPill({ status, className }: { status: Status; className?: string }) {
  return (
    <span
      title={statusHelp[status]}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
        tone[status],
        className,
      )}
    >
      <span aria-hidden className="size-1.5 rounded-full bg-current" />
      {statusLabel[status]}
    </span>
  );
}
