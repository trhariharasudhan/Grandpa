import { Cpu, Languages, ShieldCheck, ArrowUp } from "lucide-react";
import { asset } from "@/lib/site";

// The home hero's picture: a Grandpa chat window with a Thanglish request and
// its answer, and three facts floating around it. An illustration, labelled
// as an example, not a recorded reply.
export function HeroStage() {
  return (
    <div className="hero-stage relative mx-auto w-full max-w-[540px] pt-9 pb-6" aria-label="Example: asking Grandpa for a leave mail in Thanglish">
      <div className="relative overflow-hidden rounded-[24px] border border-border bg-card-solid shadow-[0_40px_120px_-40px_rgba(98,68,197,0.55)]">
        <div className="flex items-center gap-3 border-b border-border px-5 py-3.5">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={asset("/mark.svg")} alt="" width={22} height={22} className="size-[22px]" />
          <span className="font-display font-semibold text-ink">Grandpa</span>
          <span className="ml-auto inline-flex items-center gap-1.5 rounded-full border border-border px-2.5 py-1 text-xs text-muted-foreground">
            <span className="size-1.5 rounded-full bg-success" aria-hidden /> Odin Fast, on this PC
          </span>
        </div>

        <div className="space-y-4 px-5 py-6">
          <div className="hs-in flex justify-end" style={{ animationDelay: "0.15s" }}>
            <p className="max-w-[80%] rounded-3xl rounded-br-lg bg-violet px-4 py-2.5 text-[0.95rem] text-white">
              Naalaiku leave venum, oru mail eluthi kudu
            </p>
          </div>
          <div className="hs-in max-w-[92%]" style={{ animationDelay: "0.55s" }}>
            <p className="text-[0.95rem] text-ink">Sari! Here is a short one you can send:</p>
            <div className="mt-3 rounded-2xl border border-border bg-background/60 p-4 text-sm leading-relaxed text-foreground">
              <p className="font-medium text-ink">Leave request for tomorrow</p>
              <p className="mt-2">Hi, I would like to take leave tomorrow for a personal matter. I will finish today&apos;s work before I log off.</p>
              <p className="mt-2">Thank you.</p>
            </div>
          </div>
        </div>

        <div className="px-5 pb-5">
          <div className="flex items-center gap-2 rounded-full border border-border-strong bg-background/60 py-1.5 pl-4 pr-1.5 text-sm text-muted-foreground">
            Ask Grandpa
            <span className="ml-auto inline-flex size-8 items-center justify-center rounded-full bg-btn text-btn-ink" aria-hidden>
              <ArrowUp className="size-4" />
            </span>
          </div>
        </div>
      </div>

      <Fact className="-left-4 -top-1 sm:-left-10" delay="0.9s" icon={<Cpu className="size-4 text-primary" aria-hidden />}>
        Runs on your computer
      </Fact>
      <Fact className="-right-2 -top-1 sm:-right-6" delay="1.1s" icon={<Languages className="size-4 text-gold" aria-hidden />}>
        English, Tamil, Thanglish
      </Fact>
      <Fact className="bottom-10 left-6" delay="1.3s" icon={<ShieldCheck className="size-4 text-success" aria-hidden />}>
        Chats stay on your PC
      </Fact>
      <p className="mt-6 text-center text-xs text-muted-foreground">Example conversation</p>
    </div>
  );
}

function Fact({ className, delay, icon, children }: { className: string; delay: string; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <span
      className={`hs-in absolute hidden items-center gap-2 rounded-full border border-border bg-card-solid px-3.5 py-2 text-sm text-ink shadow-lg sm:inline-flex ${className}`}
      style={{ animationDelay: delay }}
    >
      {icon}
      {children}
    </span>
  );
}
