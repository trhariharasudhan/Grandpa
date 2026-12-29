// A real exchange, copied from the clean-install test on a fresh Windows PC
// (GitHub Actions run 51962265543, 26 Dec 2026, model odin-mini). Do not edit
// the replies into something Grandpa did not say.
const lines: { who: "you" | "grandpa" | "meta"; text: string }[] = [
  { who: "meta", text: "Grandpa v1.0.1 | odin-mini" },
  { who: "you", text: "What is 12 times 7?" },
  { who: "grandpa", text: "12 times 7 is 84." },
  { who: "you", text: "Open notepad" },
  {
    who: "grandpa",
    text: "I don't control the PC from the terminal or the app; here I just chat. Opening apps, files or the browser is Grandpa Spider's job, and Spider is in testing.",
  },
  { who: "you", text: "/model" },
  { who: "grandpa", text: "Odin Models  ·  Mini: small chats on a low-memory PC (in use)" },
];

export function HeroTranscript() {
  return (
    <figure className="overflow-hidden rounded-xl border bg-terminal text-[0.9rem] text-[#e5e7eb] shadow-[0_30px_80px_-40px_rgba(98,68,197,0.55)]">
      <div className="flex items-center gap-2 border-b border-white/10 px-4 py-2.5 text-xs text-white/55">
        <span className="flex gap-1.5" aria-hidden>
          <span className="size-2.5 rounded-full bg-[#ff5f57]" />
          <span className="size-2.5 rounded-full bg-[#febc2e]" />
          <span className="size-2.5 rounded-full bg-[#28c840]" />
        </span>
        <span className="ml-2">Windows PowerShell</span>
      </div>
      <div className="space-y-3 px-5 py-5 font-mono leading-relaxed">
        <p className="line-in text-white/60" style={{ animationDelay: "0ms" }}>
          PS C:\Users\you&gt; <span className="text-[#d4b06a]">grandpa</span>
        </p>
        {lines.map((l, i) => (
          <p
            key={i}
            className="line-in"
            style={{ animationDelay: `${250 + i * 380}ms` }}
          >
            {l.who === "meta" && <span className="text-white/45">{l.text}</span>}
            {l.who === "you" && (
              <>
                <span className="text-[#8b6cf0]">You &gt; </span>
                {l.text}
              </>
            )}
            {l.who === "grandpa" && (
              <>
                <span className="text-[#d4b06a]">Grandpa &gt; </span>
                <span className="text-white/90">{l.text}</span>
              </>
            )}
          </p>
        ))}
        <p className="line-in" style={{ animationDelay: `${250 + lines.length * 380}ms` }}>
          <span className="text-[#8b6cf0]">You &gt; </span>
          <span className="caret inline-block h-4 w-2 translate-y-0.5 bg-white/70" aria-hidden />
        </p>
      </div>
      <figcaption className="border-t border-white/10 px-5 py-2.5 text-xs text-white/50">
        A real reply, recorded on a fresh Windows PC during the install test, 26 Dec 2026.
      </figcaption>
    </figure>
  );
}
