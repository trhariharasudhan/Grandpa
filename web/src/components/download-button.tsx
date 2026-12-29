import Link from "next/link";
import { Download } from "lucide-react";
import { release } from "@/lib/site";
import { cn } from "@/lib/utils";

// Downloads go through Grandpa on the web: the visitor signs in with a
// verified email (or Google / GitHub), then gets the installer there. Before
// the release exists the panel says when it will be out.
export function DownloadButton({ className }: { className?: string }) {
  return (
    <Link
      href="/chat/?download=1"
      className={cn(
        "inline-flex items-center gap-2 rounded-full bg-btn text-btn-ink transition-[background,color,box-shadow] hover:bg-violet hover:text-white hover:shadow-[0_16px_40px_-14px_rgba(98,68,197,0.8)] px-5 py-3 font-medium ",
        className,
      )}
    >
      <Download className="size-4" aria-hidden />
      {release.published ? "Download for Windows" : `Get Grandpa (out ${release.plannedDate})`}
    </Link>
  );
}
