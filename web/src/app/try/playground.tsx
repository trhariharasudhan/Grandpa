"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowUp, Square, RotateCcw, Cpu, ShieldCheck } from "lucide-react";
import type { WebWorkerMLCEngine, InitProgressReport, ChatCompletionMessageParam } from "@mlc-ai/web-llm";

// Odin Mini, browser edition: the same base model as odin-mini on Windows,
// built for WebGPU. Everything runs on the visitor's device.
const MODEL_ID = "Qwen2.5-0.5B-Instruct-q4f16_1-MLC";
const SYSTEM = `You are Grandpa, a friendly AI assistant. Right now you are running as Odin Mini inside the user's web browser, on their own device; nothing they type is sent to a server.
Answer the user's question directly and briefly, in plain text, in the user's language (English, Tamil or Thanglish).
Thanglish is Tamil written in English letters (for example "naan naalaiku varen" means "I will come tomorrow"). When the user writes Thanglish, reply in simple Thanglish; when asked to translate, give the English meaning.
You cannot open apps, browse, remember past visits or control the computer here.
If asked what powers you: you are Grandpa running Odin Mini, an Odin model built on an open-source base model that Grandpa did not train.
If you are not sure of a fact, say so briefly.`;
const EXAMPLES: ChatCompletionMessageParam[] = [
  { role: "user", content: "Who are you?" },
  { role: "assistant", content: "I'm Grandpa, running as Odin Mini right here in your browser." },
  { role: "user", content: "Epdi irukeenga?" },
  { role: "assistant", content: "Naan nalla irukken, nandri! Ungalukku enna help venum?" },
  { role: "user", content: "Indha sentence-a English-la sollu: enaku pasikudhu" },
  { role: "assistant", content: '"I am hungry."' },
];
const MAX_TURNS = 8;

type Msg = { role: "user" | "assistant"; content: string };
type Phase = "checking" | "unsupported" | "idle" | "loading" | "ready" | "answering" | "error";

export function Playground() {
  const [phase, setPhase] = useState<Phase>("checking");
  const [progress, setProgress] = useState<{ pct: number; text: string }>({ pct: 0, text: "" });
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [error, setError] = useState("");
  const engine = useRef<WebWorkerMLCEngine | null>(null);
  const feed = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      const gpu = (navigator as Navigator & { gpu?: { requestAdapter: () => Promise<unknown> } }).gpu;
      let ok = false;
      try {
        ok = Boolean(gpu && (await gpu.requestAdapter()));
      } catch {
        ok = false;
      }
      if (alive) setPhase(ok ? "idle" : "unsupported");
    })();
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    feed.current?.scrollTo({ top: feed.current.scrollHeight });
  }, [messages]);

  async function load() {
    setPhase("loading");
    setError("");
    try {
      const { CreateWebWorkerMLCEngine } = await import("@mlc-ai/web-llm");
      const worker = new Worker(new URL("./odin-worker.ts", import.meta.url), { type: "module" });
      engine.current = await CreateWebWorkerMLCEngine(worker, MODEL_ID, {
        initProgressCallback: (r: InitProgressReport) =>
          setProgress({ pct: Math.round(r.progress * 100), text: friendly(r.text) }),
      });
      setPhase("ready");
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(/network|fetch|cache/i.test(msg) ? "The download was interrupted. Check the internet connection and press Try again; it carries on from where it stopped." : msg);
      setPhase("error");
    }
  }

  async function send(text: string) {
    const q = text.trim();
    if (!q || !engine.current || phase !== "ready") return;
    const history: Msg[] = [...messages, { role: "user", content: q }];
    setMessages([...history, { role: "assistant", content: "" }]);
    setInput("");
    setPhase("answering");
    try {
      const recent = history.slice(-MAX_TURNS * 2);
      const stream = await engine.current.chat.completions.create({
        messages: [{ role: "system", content: SYSTEM }, ...EXAMPLES, ...recent],
        stream: true,
        temperature: 0.3,
        max_tokens: 512,
      });
      let answer = "";
      for await (const chunk of stream) {
        answer += chunk.choices[0]?.delta?.content ?? "";
        setMessages([...history, { role: "assistant", content: answer }]);
      }
      if (!answer.trim()) setMessages([...history, { role: "assistant", content: "(no answer)" }]);
    } catch (e) {
      setMessages([...history, { role: "assistant", content: "Something went wrong: " + (e instanceof Error ? e.message : String(e)) }]);
    } finally {
      setPhase("ready");
    }
  }

  function stop() {
    engine.current?.interruptGenerate();
  }

  function clear() {
    setMessages([]);
    engine.current?.resetChat().catch(() => {});
  }

  return (
    <div className="mx-auto max-w-3xl px-5">
      <div className="overflow-hidden rounded-xl border bg-card">
        <div className="flex items-center justify-between border-b px-5 py-3 text-sm">
          <span className="flex items-center gap-2 font-medium">
            <Cpu className="size-4 text-primary" aria-hidden /> Odin Mini, in your browser
          </span>
          {messages.length > 0 && (
            <button type="button" onClick={clear} className="flex items-center gap-1.5 text-muted-foreground hover:text-foreground">
              <RotateCcw className="size-3.5" aria-hidden /> New chat
            </button>
          )}
        </div>

        <div ref={feed} className="h-[26rem] space-y-5 overflow-y-auto px-5 py-6" aria-live="polite">
          {phase === "checking" && <p className="text-muted-foreground">Checking your browser…</p>}
          {phase === "unsupported" && (
            <div className="space-y-3">
              <p className="font-medium">This browser can&apos;t run Odin Mini.</p>
              <p className="text-muted-foreground">
                It needs WebGPU, which works in recent Chrome and Edge on a computer. Phones and some browsers do not
                have it yet. You can still{" "}
                <Link href="/download/" className="text-primary underline underline-offset-2">
                  download Grandpa for Windows
                </Link>
                , where Odin models run much faster.
              </p>
            </div>
          )}
          {phase === "idle" && (
            <div className="space-y-4">
              <p className="text-lg">Talk to Grandpa without installing anything.</p>
              <ul className="space-y-2 text-muted-foreground">
                <li className="flex gap-2"><ShieldCheck className="mt-0.5 size-4 shrink-0 text-success" aria-hidden /> The model runs on your device. What you type is not sent anywhere.</li>
                <li className="flex gap-2"><ShieldCheck className="mt-0.5 size-4 shrink-0 text-success" aria-hidden /> It downloads once (a few hundred MB) and stays in your browser for next time.</li>
                <li className="flex gap-2"><ShieldCheck className="mt-0.5 size-4 shrink-0 text-success" aria-hidden /> Only chat here: no memory, voice, files or reminders. Those are in the Windows app.</li>
              </ul>
              <button type="button" onClick={load} className="rounded-full bg-btn text-btn-ink transition-[background,color,box-shadow] hover:bg-violet hover:text-white hover:shadow-[0_16px_40px_-14px_rgba(98,68,197,0.8)] px-5 py-3 font-medium ">
                Start Odin Mini
              </button>
            </div>
          )}
          {phase === "loading" && (
            <div className="space-y-3">
              <p>Getting Odin Mini ready… {progress.pct}%</p>
              <div className="h-2 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuenow={progress.pct} aria-valuemin={0} aria-valuemax={100}>
                <div className="h-full bg-primary transition-[width]" style={{ width: `${progress.pct}%` }} />
              </div>
              <p className="text-sm text-muted-foreground">{progress.text}</p>
            </div>
          )}
          {phase === "error" && (
            <div className="space-y-3">
              <p className="font-medium">Odin Mini could not start.</p>
              <p className="text-sm text-muted-foreground break-words">{error}</p>
              <button type="button" onClick={load} className="rounded-lg border px-4 py-2 hover:bg-accent">Try again</button>
            </div>
          )}
          {(phase === "ready" || phase === "answering") && messages.length === 0 && (
            <div className="flex flex-wrap gap-2">
              {["Who are you?", "Explain what RAM is in two lines", "Indha sentence-a English-la sollu: naan naalaiku varen"].map((s) => (
                <button key={s} type="button" onClick={() => send(s)} className="rounded-full border px-3.5 py-1.5 text-sm hover:bg-accent">
                  {s}
                </button>
              ))}
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={m.role === "user" ? "flex justify-end" : ""}>
              <p className={m.role === "user" ? "max-w-[85%] rounded-2xl bg-accent px-4 py-2.5" : "max-w-[95%] whitespace-pre-wrap leading-relaxed"}>
                {m.content || <span className="text-muted-foreground">Thinking…</span>}
              </p>
            </div>
          ))}
        </div>

        <form
          className="flex items-end gap-2 border-t p-3"
          onSubmit={(e) => {
            e.preventDefault();
            send(input);
          }}
        >
          <label htmlFor="try-input" className="sr-only">Message Grandpa</label>
          <textarea
            id="try-input"
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(input);
              }
            }}
            disabled={phase !== "ready" && phase !== "answering"}
            placeholder={phase === "ready" || phase === "answering" ? "Ask Grandpa" : "Start Odin Mini first"}
            maxLength={2000}
            className="max-h-40 min-h-11 flex-1 resize-none rounded-lg bg-background px-3.5 py-2.5 outline-none ring-1 ring-input focus:ring-ring disabled:opacity-60"
          />
          {phase === "answering" ? (
            <button type="button" onClick={stop} aria-label="Stop" className="inline-flex size-11 items-center justify-center rounded-lg border hover:bg-accent">
              <Square className="size-4" />
            </button>
          ) : (
            <button type="submit" aria-label="Send" disabled={phase !== "ready" || !input.trim()} className="inline-flex size-11 items-center justify-center rounded-full bg-btn text-btn-ink transition-[background,color,box-shadow] hover:bg-violet hover:text-white hover:shadow-[0_16px_40px_-14px_rgba(98,68,197,0.8)]   disabled:opacity-40">
              <ArrowUp className="size-4" />
            </button>
          )}
        </form>
      </div>
      <p className="mt-4 text-sm text-muted-foreground">
        Odin Mini is small: quick, but it makes mistakes, and its Tamil is basic. Odin Fast and Odin Brain run in the
        Windows app.
      </p>
    </div>
  );
}

// The engine's progress lines name its internals; show plain words instead.
function friendly(text: string) {
  if (/fetch|download|cache/i.test(text)) return "Downloading the model (first time only)…";
  if (/shader|compil|gpu|load/i.test(text)) return "Starting it on your graphics chip…";
  return "Working…";
}
