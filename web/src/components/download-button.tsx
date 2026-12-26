import Link from "next/link";
import { Download } from "lucide-react";
import { release, site } from "@/lib/site";
import { cn } from "@/lib/utils";

// Never a fake button: before the release exists it goes to the download page,
// which says when it will be out.
export function DownloadButton({ className }: { className?: string }) {
  const href = release.published ? `${site.releases}/latest/download/${release.installerName}` : "/download/";
  const cls = cn(
    "inline-flex items-center gap-2 rounded-lg bg-gold px-5 py-3 font-medium text-gold-ink transition-opacity hover:opacity-90",
    className,
  );
  const label = (
    <>
      <Download className="size-4" aria-hidden />
      {release.published ? "Download for Windows" : `Download (out ${release.plannedDate})`}
    </>
  );
  return release.published ? (
    <a href={href} className={cls}>
      {label}
    </a>
  ) : (
    <Link href={href} className={cls}>
      {label}
    </Link>
  );
}
