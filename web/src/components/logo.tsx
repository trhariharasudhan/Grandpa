import Link from "next/link";
import { asset } from "@/lib/site";

export function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2.5 font-display text-lg font-semibold tracking-tight">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={asset("/mark.svg")} alt="" width={26} height={26} className="size-[26px]" />
      Grandpa
    </Link>
  );
}
