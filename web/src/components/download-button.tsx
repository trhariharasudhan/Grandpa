import Link from "next/link";
import { Download } from "lucide-react";
import { release, site } from "@/lib/site";
import { cn } from "@/lib/utils";

// Never a fake button: before the release exists it goes to the download page,
// which says when it will be out.
export function DownloadButton({ className }: { className?: string }) {
  const href = release.published ? `${site.releases}/latest/download/${release.installerName}` : "/download/";
  const cls = cn(
    "inline-flex items-center gap-2 rounded-full bg-btn text-btn-ink transition-[background,color,box-shadow] hover:bg-violet hover:text-white hover:shadow-[0_16px_40px_-14px_rgba(98,68,197,0.8)] px-5 py-3 font-medium ",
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
