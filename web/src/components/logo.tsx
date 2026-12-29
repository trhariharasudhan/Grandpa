import Link from "next/link";
import { asset } from "@/lib/site";

export function Logo() {
  return (
    <Link href="/" className="group flex items-center gap-2.5 font-display text-[1.3rem] font-bold tracking-[-0.03em]">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={asset("/mark.svg")} alt="" width={26} height={26} className="size-[28px] drop-shadow-[0_4px_12px_rgba(212,176,106,0.3)] transition-transform duration-500 group-hover:-rotate-[14deg] group-hover:scale-110" />
      <span className="word-shine">Grandpa</span>
    </Link>
  );
}
