"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import type { Session } from "@supabase/supabase-js";
import type { WebWorkerMLCEngine, InitProgressReport } from "@mlc-ai/web-llm";
import {
  ArrowUp,
  Square,
  Plus,
  Trash2,
  LogOut,
  PanelLeft,
  ChevronDown,
  Check,
  Download,
  LoaderCircle,
  Cpu,
  Copy,
  BarChart3,
} from "lucide-react";
import { supabase } from "@/lib/supabase";
import { asset } from "@/lib/site";
import { ThemeToggle } from "@/components/theme-toggle";
import { AuthCard, NewPasswordCard } from "./auth-card";
import { cleanAddress, linkNote, readAuthLink, type LinkNote } from "./auth-link";
import { StatsPanel, loadStats } from "./stats-panel";
import { DownloadPanel } from "./download-panel";
import { MODELS, EXAMPLES, modelByKey, systemPrompt, type OdinModel } from "./models";
import { loadChats, saveChats, newChat, titleFrom, pref, setPref, type Chat, type Msg } from "./store";

type Engine = "nogpu" | "off" | "loading" | "ready" | "answering" | "error";
const MAX_TURNS = 8;
const NO_MESSAGES: Msg[] = [];

export function ChatApp() {
  const [session, setSession] = useState<Session | null | undefined>(undefined);

  const [note, setNote] = useState<LinkNote | null>(null);
  const [newPassword, setNewPassword] = useState(false);
  const [ready, setReady] = useState(false); // the link that opened the page is dealt with

  useEffect(() => {
    // Read the address before the library uses up the link in it.
    const link = readAuthLink(window.location.href);
    const auth = supabase().auth;
    const { data } = auth.onAuthStateChange((_event, s) => setSession(s));
    let alive = true;
    (async () => {
      const { error } = await auth.initialize();
      const { data } = await auth.getSession();
      if (!alive) return;
      const codeLeft = link.code && readAuthLink(window.location.href).code;
      const result = linkNote(link, error?.message ?? null, codeLeft);
      // Already signed in here: only a failed reset link is worth stopping for.
      setNote(data.session && !link.reset ? null : result);
      setNewPassword(link.reset && !result && Boolean(data.session));
      window.history.replaceState(window.history.state, "", cleanAddress(window.location.href, Boolean(result) || !data.session));
      setSession(data.session);
      setReady(true);
    })();
    return () => {
      alive = false;
      data.subscription.unsubscribe();
    };
  }, []);

  function passwordDone() {
    window.history.replaceState(window.history.state, "", cleanAddress(window.location.href, true));
    setNewPassword(false);
  }

  useEffect(() => {
    if (session) supabase().rpc("touch_last_seen").then(() => {}, () => {});
  }, [session?.user.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!ready || session === undefined) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-background">
        <LoaderCircle className="size-6 animate-spin text-primary" aria-label="Loading" />
      </div>
    );
  }
  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-background">
      <style>{"body{overflow:hidden}"}</style>
      {!session ? (
        <AuthCard note={note} />
      ) : newPassword ? (
        <NewPasswordCard email={session.user.email ?? "your account"} onDone={passwordDone} />
      ) : note ? (
        <AuthCard note={note} onContinue={() => setNote(null)} />
      ) : (
        <Workspace key={session.user.id} session={session} />
      )}
    </div>
  );
}

function Workspace({ session }: { session: Session }) {
  const uid = session.user.id;
  const meta = session.user.user_metadata as { full_name?: string; name?: string; user_name?: string };
  const displayName = meta.full_name || meta.name || meta.user_name || (session.user.email ?? "").split("@")[0];

  // Workspace only renders in the browser, after sign-in, so storage is there.
  const [chats, setChats] = useState<Chat[]>(() => loadChats(uid));
  const [activeId, setActiveId] = useState<string>(() => loadChats(uid)[0]?.id ?? "");
  const [input, setInput] = useState("");
  const [sidebar, setSidebar] = useState(false);
  const [modelKey, setModelKey] = useState<OdinModel["key"]>(() => (pref("model") === "fast" ? "fast" : "mini"));
  const [picker, setPicker] = useState(false);
  const [engineState, setEngineState] = useState<Engine>("off");
  const [loadedKey, setLoadedKey] = useState<string>("");
  const [progress, setProgress] = useState({ pct: 0, text: "" });
  const [error, setError] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  const [showStats, setShowStats] = useState(false);
  // ?download=1 (from the site's Download buttons) opens the download panel.
  const [showDownload, setShowDownload] = useState(() => new URLSearchParams(window.location.search).has("download"));
  const [signingOut, setSigningOut] = useState(false);
  const engine = useRef<WebWorkerMLCEngine | null>(null);
  const feed = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  const model = modelByKey(modelKey);
  const active = chats.find((c) => c.id === activeId);
  const messages: Msg[] = active?.messages ?? NO_MESSAGES;

  useEffect(() => {
    feed.current?.scrollTo({ top: feed.current.scrollHeight });
  }, [messages]);

  const persist = useCallback(
    (next: Chat[]) => {
      setChats(next);
      saveChats(uid, next);
    },
    [uid],
  );

  const start = useCallback(
    async (m: OdinModel) => {
      const gpu = (navigator as Navigator & { gpu?: { requestAdapter: () => Promise<unknown> } }).gpu;
      let ok = false;
      try {
        ok = Boolean(gpu && (await gpu.requestAdapter()));
      } catch {
        ok = false;
      }
      if (!ok) {
        setEngineState("nogpu");
        return;
      }
      setEngineState("loading");
      setError("");
      setProgress({ pct: 0, text: "" });
      try {
        const webllm = await import("@mlc-ai/web-llm");
        if (engine.current) {
          await engine.current.reload(m.engineId);
        } else {
          const worker = new Worker(new URL("./odin-worker.ts", import.meta.url), { type: "module" });
          engine.current = await webllm.CreateWebWorkerMLCEngine(worker, m.engineId, {
            initProgressCallback: (r: InitProgressReport) =>
              setProgress({ pct: Math.round(r.progress * 100), text: friendly(r.text) }),
          });
        }
        setLoadedKey(m.key);
        setEngineState("ready");
      } catch (e) {
        const msg = e instanceof Error ? e.message : String(e);
        setError(
          /network|fetch|cache/i.test(msg)
            ? "The download was interrupted. Check the internet connection and press Try again; it carries on from where it stopped."
            : /memory|device lost|buffer|limit/i.test(msg)
              ? `This computer's graphics chip does not have enough memory for ${m.name}. Switch to Odin Mini.`
              : msg,
        );
        setEngineState("error");
      }
    },
    [],
  );

  // The Usage button appears only for admin accounts (the database decides).
  useEffect(() => {
    let alive = true;
    loadStats().then((st) => {
      if (!alive) return;
      setIsAdmin(st !== null);
    });
    return () => {
      alive = false;
    };
  }, []);

  // Start straight away when the model is already downloaded in this browser.
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const { hasModelInCache } = await import("@mlc-ai/web-llm");
        if (alive && (await hasModelInCache(model.engineId))) start(model);
      } catch {
        // Not cached or storage blocked: the user presses Start.
      }
    })();
    return () => {
      alive = false;
    };
    // Only on first entry; switching models goes through chooseModel.
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  function chooseModel(key: OdinModel["key"]) {
    setPicker(false);
    if (key === modelKey) return;
    setModelKey(key);
    setPref("model", key);
    if (engineState === "ready" || engineState === "error") start(modelByKey(key));
  }

  // Sign out of this browser even when the sign-in service cannot be
  // reached: the server-side sign-out is tried first, then the local one.
  async function signOut() {
    setSigningOut(true);
    const auth = supabase().auth;
    const { error } = await auth.signOut();
    if (error) await auth.signOut({ scope: "local" });
    setSigningOut(false);
  }

  function startNewChat() {
    setActiveId("");
    setInput("");
    setSidebar(false);
    box.current?.focus();
  }

  function removeChat(id: string) {
    const next = chats.filter((c) => c.id !== id);
    persist(next);
    if (id === activeId) setActiveId(next[0]?.id ?? "");
  }

  async function send(text: string) {
    const q = text.trim();
    if (!q || !engine.current || engineState !== "ready") return;
    let chat = active;
    if (!chat) chat = { ...newChat(), title: titleFrom(q) };
    const history: Msg[] = [...chat.messages, { role: "user", content: q }];
    const id = chat.id;
    const title = chat.messages.length === 0 ? titleFrom(q) : chat.title;
    let others = chats.filter((c) => c.id !== id);
    const write = (msgs: Msg[], save: boolean) => {
      const updated: Chat = { id, title, updated: Date.now(), messages: msgs };
      const next = [updated, ...others];
      if (save) persist(next);
      else setChats(next);
    };
    write([...history, { role: "assistant", content: "" }], true);
    setActiveId(id);
    setInput("");
    setEngineState("answering");
    let answer = "";
    try {
      const today = new Date().toLocaleDateString(undefined, { weekday: "long", year: "numeric", month: "long", day: "numeric" });
      const stream = await engine.current.chat.completions.create({
        messages: [
          { role: "system", content: systemPrompt(model, displayName, today) },
          ...EXAMPLES,
          ...history.slice(-MAX_TURNS * 2),
        ],
        stream: true,
        temperature: 0.4,
        max_tokens: 800,
        ...(model.thinking ? { extra_body: { enable_thinking: false } } : {}),
      });
      for await (const chunk of stream) {
        answer += chunk.choices[0]?.delta?.content ?? "";
        write([...history, { role: "assistant", content: clean(answer) }], false);
      }
    } catch (e) {
      answer = answer || "Something went wrong: " + (e instanceof Error ? e.message : String(e));
    } finally {
      others = chats.filter((c) => c.id !== id);
      write([...history, { role: "assistant", content: clean(answer) || "(no answer)" }], true);
      setEngineState("ready");
    }
  }

  const canType = engineState === "ready" || engineState === "answering";

  return (
    <div className="flex h-dvh">
      {/* Sidebar */}
      <aside
        className={`${sidebar ? "translate-x-0" : "-translate-x-full"} fixed inset-y-0 left-0 z-20 flex w-72 flex-col border-r border-border bg-background-2 transition-transform md:static md:translate-x-0`}
        aria-label="Chats"
      >
        <div className="flex h-16 items-center justify-between px-4">
          <Link href="/" className="flex items-center gap-2.5 font-display text-lg font-bold tracking-[-0.03em] text-ink">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={asset("/mark.svg")} alt="" width={24} height={24} className="size-6" />
            Grandpa
          </Link>
          <button type="button" onClick={() => setSidebar(false)} className="rounded-lg p-2 text-muted-foreground hover:text-ink md:hidden" aria-label="Close chats">
            <PanelLeft className="size-4" />
          </button>
        </div>
        <div className="px-3">
          <button type="button" onClick={startNewChat} className="flex h-10 w-full items-center gap-2 rounded-full border border-border-strong bg-card px-4 text-sm text-ink transition-colors hover:border-primary hover:text-primary">
            <Plus className="size-4" aria-hidden /> New chat
          </button>
        </div>
        <nav className="mt-4 flex-1 overflow-y-auto px-2">
          {chats.length === 0 ? (
            <p className="px-3 text-sm text-muted-foreground">Your chats appear here. They are saved in this browser only.</p>
          ) : (
            <ul className="space-y-0.5">
              {chats.map((c) => (
                <li key={c.id} className="group relative">
                  <button
                    type="button"
                    onClick={() => {
                      setActiveId(c.id);
                      setSidebar(false);
                    }}
                    className={`w-full truncate rounded-xl px-3 py-2 pr-9 text-left text-sm transition-colors ${c.id === activeId ? "bg-accent text-ink" : "text-foreground hover:bg-accent/60"}`}
                  >
                    {c.title}
                  </button>
                  <button
                    type="button"
                    onClick={() => removeChat(c.id)}
                    className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-muted-foreground opacity-0 hover:text-destructive focus:opacity-100 group-hover:opacity-100"
                    aria-label={`Delete chat: ${c.title}`}
                  >
                    <Trash2 className="size-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </nav>
        <div className="space-y-1 border-t border-border p-3">
          {isAdmin && (
            <button type="button" onClick={() => setShowStats(true)} className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-sm text-foreground hover:bg-accent/60">
              <BarChart3 className="size-4 text-primary" aria-hidden /> Usage
            </button>
          )}
          <button type="button" onClick={() => setShowDownload(true)} className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-sm text-foreground hover:bg-accent/60">
            <Download className="size-4 text-primary" aria-hidden /> Get Grandpa for Windows
          </button>
          <div className="flex items-center gap-2 rounded-xl px-3 py-2">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-violet text-sm font-semibold text-white" aria-hidden>
              {(displayName[0] ?? "?").toUpperCase()}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm text-ink">{displayName}</span>
              <span className="block truncate text-xs text-muted-foreground">{session.user.email}</span>
            </span>
            <button type="button" onClick={signOut} disabled={signingOut} className="rounded-lg p-2 text-muted-foreground hover:text-ink disabled:opacity-50" aria-label="Sign out" title="Sign out">
              {signingOut ? <LoaderCircle className="size-4 animate-spin" /> : <LogOut className="size-4" />}
            </button>
          </div>
        </div>
      </aside>
      {showStats && <StatsPanel onClose={() => setShowStats(false)} />}
      {showDownload && (
        <DownloadPanel
          email={session.user.email ?? ""}
          onClose={() => {
            setShowDownload(false);
            if (window.location.search) window.history.replaceState(null, "", window.location.pathname);
          }}
        />
      )}
      {sidebar && <button type="button" aria-label="Close chats" className="fixed inset-0 z-10 bg-black/40 md:hidden" onClick={() => setSidebar(false)} />}

      {/* Main */}
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center gap-2 px-3 md:px-5">
          <button type="button" onClick={() => setSidebar(true)} className="rounded-lg p-2 text-muted-foreground hover:text-ink md:hidden" aria-label="Open chats">
            <PanelLeft className="size-5" />
          </button>
          <div className="relative">
            <button
              type="button"
              onClick={() => setPicker((v) => !v)}
              aria-expanded={picker}
              className="flex items-center gap-1.5 rounded-full px-3 py-1.5 font-display font-semibold text-ink hover:bg-accent"
            >
              {model.name} <ChevronDown className="size-4 text-muted-foreground" aria-hidden />
            </button>
            {picker && (
              <div className="absolute left-0 top-full z-30 mt-2 w-80 rounded-2xl border border-border bg-card-solid p-1.5 shadow-xl" role="menu">
                {MODELS.map((m) => (
                  <button
                    key={m.key}
                    type="button"
                    role="menuitemradio"
                    aria-checked={m.key === modelKey}
                    onClick={() => chooseModel(m.key)}
                    className="flex w-full items-start gap-3 rounded-xl px-3 py-2.5 text-left hover:bg-accent"
                  >
                    <span className="flex-1">
                      <span className="block text-sm font-medium text-ink">{m.name}</span>
                      <span className="block text-xs text-muted-foreground">{m.note} Download {m.size}, once.</span>
                    </span>
                    {m.key === modelKey && <Check className="mt-0.5 size-4 text-primary" aria-hidden />}
                  </button>
                ))}
              </div>
            )}
          </div>
          <span className="ml-1 hidden items-center gap-1.5 text-xs text-muted-foreground sm:flex">
            <span className={`size-1.5 rounded-full ${engineState === "ready" || engineState === "answering" ? "bg-success" : engineState === "loading" ? "bg-gold" : "bg-muted-foreground/50"}`} aria-hidden />
            {engineState === "ready" || engineState === "answering" ? "Running on your device" : engineState === "loading" ? "Getting ready" : "Not started"}
          </span>
          <div className="ml-auto">
            <ThemeToggle />
          </div>
        </header>

        <div ref={feed} className="flex-1 overflow-y-auto" aria-live="polite">
          <div className="mx-auto w-full max-w-3xl px-4 py-6 md:px-6">
            {messages.length === 0 ? (
              <Welcome
                name={displayName}
                model={model}
                state={engineState}
                progress={progress}
                error={error}
                loadedKey={loadedKey}
                onStart={() => start(model)}
                onMini={() => chooseModel("mini")}
                onPick={(s) => send(s)}
              />
            ) : (
              <div className="space-y-6">
                {messages.map((m, i) =>
                  m.role === "user" ? (
                    <div key={i} className="flex justify-end">
                      <p className="max-w-[85%] whitespace-pre-wrap rounded-3xl bg-accent px-4 py-2.5 text-ink">{m.content}</p>
                    </div>
                  ) : (
                    <div key={i} className="group">
                      <p className="whitespace-pre-wrap leading-relaxed text-ink">
                        {m.content || <span className="inline-flex items-center gap-2 text-muted-foreground"><span className="live-dot" aria-hidden /> Thinking…</span>}
                      </p>
                      {m.content && (
                        <button
                          type="button"
                          onClick={() => navigator.clipboard?.writeText(m.content).catch(() => {})}
                          className="mt-1.5 rounded-lg p-1.5 text-muted-foreground opacity-0 hover:text-ink focus:opacity-100 group-hover:opacity-100"
                          aria-label="Copy reply"
                        >
                          <Copy className="size-3.5" />
                        </button>
                      )}
                    </div>
                  ),
                )}
                {engineState !== "ready" && engineState !== "answering" && (
                  <EngineNotice state={engineState} model={model} progress={progress} error={error} onStart={() => start(model)} onMini={() => chooseModel("mini")} />
                )}
              </div>
            )}
          </div>
        </div>

        <div className="mx-auto w-full max-w-3xl px-4 pb-4 md:px-6">
          <form
            className="flex items-end gap-2 rounded-[26px] border border-border-strong bg-card p-2 pl-4 focus-within:border-primary"
            onSubmit={(e) => {
              e.preventDefault();
              send(input);
            }}
          >
            <label htmlFor="chat-input" className="sr-only">Message Grandpa</label>
            <textarea
              id="chat-input"
              ref={box}
              rows={1}
              value={input}
              onChange={(e) => {
                setInput(e.target.value);
                e.target.style.height = "auto";
                e.target.style.height = `${Math.min(e.target.scrollHeight, 200)}px`;
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send(input);
                }
              }}
              disabled={!canType}
              placeholder={canType ? `Message Grandpa (${model.name})` : `Start ${model.name} to chat`}
              maxLength={4000}
              className="max-h-[200px] min-h-10 flex-1 resize-none bg-transparent py-2 text-ink outline-none placeholder:text-muted-foreground disabled:opacity-60"
            />
            {engineState === "answering" ? (
              <button type="button" onClick={() => engine.current?.interruptGenerate()} aria-label="Stop" className="inline-flex size-10 shrink-0 items-center justify-center rounded-full border border-border-strong text-ink hover:border-primary">
                <Square className="size-3.5 fill-current" />
              </button>
            ) : (
              <button type="submit" aria-label="Send" disabled={engineState !== "ready" || !input.trim()} className="inline-flex size-10 shrink-0 items-center justify-center rounded-full bg-btn text-btn-ink transition-colors hover:bg-violet hover:text-white disabled:opacity-30">
                <ArrowUp className="size-4" />
              </button>
            )}
          </form>
          <p className="mt-2 text-center text-xs text-muted-foreground">
            {model.name} runs on your device and can make mistakes. Chats are saved in this browser only.
          </p>
        </div>
      </main>
    </div>
  );
}

function Welcome(props: {
  name: string;
  model: OdinModel;
  state: Engine;
  progress: { pct: number; text: string };
  error: string;
  loadedKey: string;
  onStart: () => void;
  onMini: () => void;
  onPick: (s: string) => void;
}) {
  const ready = props.state === "ready" || props.state === "answering";
  const hour = new Date().getHours();
  const greet = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  return (
    <div className="flex min-h-[55vh] flex-col justify-center">
      <h1 className="font-display text-3xl font-semibold tracking-[-0.035em] text-ink md:text-4xl">
        {greet}, {props.name}.
      </h1>
      <p className="mt-2 text-lg text-muted-foreground">What can I help with? Type in English, Tamil or Thanglish.</p>
      <div className="mt-8">
        {ready ? (
          <div className="flex flex-wrap gap-2">
            {["Explain what RAM is in two lines", "Write a leave mail for tomorrow", "Indha sentence-a English-la sollu: naan naalaiku varen", "Give me 3 ideas for a weekend trip"].map((s) => (
              <button key={s} type="button" onClick={() => props.onPick(s)} className="rounded-full border border-border-strong bg-card px-4 py-2 text-sm text-foreground transition-colors hover:border-primary hover:text-primary">
                {s}
              </button>
            ))}
          </div>
        ) : (
          <EngineNotice state={props.state} model={props.model} progress={props.progress} error={props.error} onStart={props.onStart} onMini={props.onMini} />
        )}
      </div>
    </div>
  );
}

function EngineNotice(props: {
  state: Engine;
  model: OdinModel;
  progress: { pct: number; text: string };
  error: string;
  onStart: () => void;
  onMini: () => void;
}) {
  const { state, model, progress } = props;
  if (state === "nogpu") {
    return (
      <div className="rounded-[20px] border border-border bg-card p-5">
        <p className="font-medium text-ink">This browser can&apos;t run Odin models.</p>
        <p className="mt-1.5 text-sm text-muted-foreground">
          It needs WebGPU, which works in recent Chrome and Edge on a computer. Phones and some browsers do not have it
          yet. The <Link href="/download/" className="text-primary underline underline-offset-2">Windows app</Link> runs
          Odin models faster.
        </p>
      </div>
    );
  }
  if (state === "loading") {
    return (
      <div className="rounded-[20px] border border-border bg-card p-5">
        <p className="text-ink">Getting {model.name} ready… {progress.pct}%</p>
        <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuenow={progress.pct} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-full bg-primary transition-[width]" style={{ width: `${progress.pct}%` }} />
        </div>
        <p className="mt-2 text-sm text-muted-foreground">{progress.text}</p>
      </div>
    );
  }
  if (state === "error") {
    return (
      <div className="rounded-[20px] border border-border bg-card p-5">
        <p className="font-medium text-ink">{model.name} could not start.</p>
        <p className="mt-1.5 break-words text-sm text-muted-foreground">{props.error}</p>
        <div className="mt-4 flex gap-2">
          <button type="button" onClick={props.onStart} className="rounded-full border border-border-strong px-4 py-2 text-sm text-ink hover:border-primary">Try again</button>
          {model.key !== "mini" && (
            <button type="button" onClick={props.onMini} className="rounded-full bg-btn px-4 py-2 text-sm text-btn-ink hover:bg-violet hover:text-white">Use Odin Mini</button>
          )}
        </div>
      </div>
    );
  }
  return (
    <div className="flex flex-col items-start gap-3 rounded-[20px] border border-border bg-card p-5 sm:flex-row sm:items-center">
      <Cpu className="size-5 shrink-0 text-primary" aria-hidden />
      <p className="flex-1 text-sm text-foreground">
        {model.name} runs on this device. It downloads once ({model.size}) and starts instantly next time.
      </p>
      <button type="button" onClick={props.onStart} className="rounded-full bg-btn px-5 py-2.5 text-sm font-medium text-btn-ink transition-colors hover:bg-violet hover:text-white">
        Start {model.name}
      </button>
    </div>
  );
}

// Qwen3 may still emit an empty think block; never show it.
function clean(text: string): string {
  return text.replace(/<think>[\s\S]*?(<\/think>|$)/g, "").trimStart();
}

function friendly(text: string) {
  if (/fetch|download|cache/i.test(text)) return "Downloading the model (first time only)…";
  if (/shader|compil|gpu|load/i.test(text)) return "Starting it on your graphics chip…";
  return "Working…";
}
