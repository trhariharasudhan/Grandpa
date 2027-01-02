"use client";

import { useState } from "react";
import { Mail, LoaderCircle } from "lucide-react";
import { supabase } from "@/lib/supabase";
import Link from "next/link";
import { Logo } from "@/components/logo";
import { accounts, asset } from "@/lib/site";
import type { AuthMode, LinkNote } from "./auth-link";

function chatUrl() {
  return `${window.location.origin}${asset("/chat/")}`;
}

function plain(message: string): string {
  if (/invalid login/i.test(message)) return "That email and password do not match. Check them, or reset the password.";
  if (/not confirmed/i.test(message)) return "Open the link in the email we sent you first, then sign in.";
  if (/provider is not enabled|unsupported provider/i.test(message))
    return "This sign-in option is being set up. Use email for now.";
  if (/already registered/i.test(message)) return "There is already an account with this email. Sign in instead.";
  if (/different from the old/i.test(message)) return "That is your current password. Choose a different one.";
  if (/session missing|session.*not.*found/i.test(message)) return "This reset link has expired. Ask for a new one.";
  if (/rate limit/i.test(message)) return "Too many tries. Wait a minute and try again.";
  if (/password/i.test(message) && /6|short|weak/i.test(message)) return "Use a password of at least 8 characters.";
  if (/failed to fetch|networkerror|load failed/i.test(message))
    return "Could not reach the sign-in service. Check the internet connection, turn off any ad or privacy blocker for this page, and try again.";
  return message || "Something went wrong. Try again.";
}

// `note` says what happened to the link that opened the page. `onContinue` is
// there when this browser is signed in already, so a dead link is no dead end.
export function AuthCard({ note, onContinue }: { note?: LinkNote | null; onContinue?: () => void }) {
  const [mode, setMode] = useState<AuthMode>(note?.mode ?? "signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(note?.kind === "error" ? note.text : "");
  const [notice, setNotice] = useState(note?.kind === "notice" ? note.text : "");

  function changeMode(next: AuthMode) {
    setMode(next);
    setError("");
    setNotice("");
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const auth = supabase().auth;
    try {
      if (mode === "signin") {
        const { error } = await auth.signInWithPassword({ email, password });
        if (error) throw error;
      } else if (mode === "signup") {
        if (password.length < 8) throw new Error("Use a password of at least 8 characters.");
        const { data, error } = await auth.signUp({
          email,
          password,
          options: { emailRedirectTo: chatUrl(), data: { full_name: name.trim() } },
        });
        if (error) throw error;
        if (!data.session) setNotice(`We sent a link to ${email}. Open it to finish creating your account. Not in your inbox? Look in Spam.`);
      } else {
        const { error } = await auth.resetPasswordForEmail(email, { redirectTo: `${chatUrl()}?reset=1` });
        if (error) throw error;
        setNotice(`If ${email} has an account, a reset link is on its way. Look in Spam too, and open it in this browser.`);
      }
    } catch (err) {
      const raw = err instanceof Error ? err.message : String(err);
      console.error("Grandpa sign-in:", err);
      setError(plain(raw));
    } finally {
      setBusy(false);
    }
  }

  async function oauth(provider: "google" | "github") {
    setError("");
    const { error } = await supabase().auth.signInWithOAuth({ provider, options: { redirectTo: chatUrl() } });
    if (error) setError(plain(error.message));
  }

  const title = mode === "signin" ? "Sign in to Grandpa" : mode === "signup" ? "Create your Grandpa account" : "Reset your password";
  const action = mode === "signin" ? "Sign in" : mode === "signup" ? "Create account" : "Send reset link";

  return (
    <Shell
      title={title}
      footer={
        <p className="mt-6 text-center text-xs text-muted-foreground">
          By continuing you agree to the <Link href="/terms/" className="underline underline-offset-2">terms</Link> and{" "}
          <Link href="/privacy/" className="underline underline-offset-2">privacy notice</Link>.
        </p>
      }
    >
          <p className="mt-2 text-sm text-muted-foreground">
            {mode === "reset"
              ? "Enter your email and we will send you a link."
              : "Your account keeps your place. Chats stay in this browser; the model runs on your device."}
          </p>

          <Messages error={error} notice={notice} />

          {mode !== "reset" && (
            <div className="mt-6 grid gap-2.5">
              <button type="button" onClick={() => oauth("google")} className="flex h-11 items-center justify-center gap-2.5 rounded-full border border-border-strong bg-card text-ink transition-colors hover:border-primary">
                <GoogleMark /> Continue with Google
              </button>
              <button type="button" onClick={() => oauth("github")} className="flex h-11 items-center justify-center gap-2.5 rounded-full border border-border-strong bg-card text-ink transition-colors hover:border-primary">
                <GitHubMark /> Continue with GitHub
              </button>
              <div className="my-2 flex items-center gap-3 text-xs text-muted-foreground">
                <span className="h-px flex-1 bg-border" /> or with email <span className="h-px flex-1 bg-border" />
              </div>
            </div>
          )}

          <form onSubmit={submit} className={mode === "reset" ? "mt-6 grid gap-3" : "grid gap-3"}>
            {mode === "signup" && (
              <Field id="auth-name" label="Your name" value={name} onChange={setName} autoComplete="name" />
            )}
            <Field id="auth-email" label="Email" type="email" value={email} onChange={setEmail} autoComplete="email" required />
            {mode !== "reset" && (
              <Field
                id="auth-password"
                label="Password"
                type="password"
                value={password}
                onChange={setPassword}
                autoComplete={mode === "signup" ? "new-password" : "current-password"}
                required
                minLength={mode === "signup" ? 8 : undefined}
              />
            )}
            <button type="submit" disabled={busy} className={SUBMIT}>
              {busy && <LoaderCircle className="size-4 animate-spin" aria-hidden />} {action}
            </button>
          </form>

          <div className="mt-5 flex flex-wrap justify-between gap-2 text-sm">
            {mode === "signin" && !accounts.emailMail ? (
              <p className="text-muted-foreground">New here? Continue with Google or GitHub above.</p>
            ) : mode === "signin" ? (
              <>
                <button type="button" onClick={() => changeMode("signup")} className="text-primary hover:underline">Create an account</button>
                <button type="button" onClick={() => changeMode("reset")} className="text-muted-foreground hover:text-ink">Forgot password?</button>
              </>
            ) : (
              <button type="button" onClick={() => changeMode("signin")} className="text-primary hover:underline">I already have an account</button>
            )}
            {onContinue && <button type="button" onClick={onContinue} className="text-muted-foreground hover:text-ink">Back to your chats</button>}
          </div>
    </Shell>
  );
}

// Opened by a reset link: the link has signed this browser in, and the person
// now chooses the password they will use here and in the Windows app.
export function NewPasswordCard({ email, onDone }: { email: string; onDone: () => void }) {
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (password.length < 8) return setError("Use a password of at least 8 characters.");
    if (password !== again) return setError("The two passwords are not the same. Type them again.");
    setBusy(true);
    try {
      const { error } = await supabase().auth.updateUser({ password });
      if (error) throw error;
      setSaved(true);
    } catch (err) {
      console.error("Grandpa new password:", err);
      setError(plain(err instanceof Error ? err.message : String(err)));
    } finally {
      setBusy(false);
    }
  }

  if (saved) {
    return (
      <Shell title="Password changed">
        <p role="status" className="mt-2 text-sm text-muted-foreground">
          Use your new password from now on, here and in Grandpa for Windows.
        </p>
        <button type="button" onClick={onDone} className={`w-full ${SUBMIT} mt-6`}>Continue to chat</button>
      </Shell>
    );
  }
  return (
    <Shell title="Choose a new password">
      <p className="mt-2 text-sm wrap-anywhere text-muted-foreground">For {email}. At least 8 characters.</p>
      <Messages error={error} notice="" />
      <form onSubmit={submit} className="mt-6 grid gap-3">
        <input type="email" value={email} autoComplete="username" readOnly hidden />
        <Field id="auth-new-password" label="New password" type="password" value={password} onChange={setPassword} autoComplete="new-password" required minLength={8} />
        <Field id="auth-new-password-again" label="New password again" type="password" value={again} onChange={setAgain} autoComplete="new-password" required minLength={8} />
        <button type="submit" disabled={busy} className={SUBMIT}>
          {busy && <LoaderCircle className="size-4 animate-spin" aria-hidden />} Save password
        </button>
      </form>
      <button type="button" onClick={onDone} className="mt-5 text-sm text-muted-foreground hover:text-ink">Keep my old password</button>
    </Shell>
  );
}

const SUBMIT =
  "mt-1 flex h-11 items-center justify-center gap-2 rounded-full bg-btn font-medium text-btn-ink transition-colors hover:bg-violet hover:text-white disabled:opacity-60";

function Shell({ title, footer, children }: { title: string; footer?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="relative flex min-h-dvh items-center justify-center px-5 py-12">
      <div className="hero-grid pointer-events-none absolute inset-0" aria-hidden />
      <div className="hero-glow pointer-events-none absolute inset-0" aria-hidden />
      <div className="relative w-full max-w-sm">
        <div className="mb-8 flex justify-center">
          <Logo />
        </div>
        <div className="rounded-[20px] border border-border bg-card-solid p-7 shadow-xl">
          <h1 className="font-display text-2xl font-semibold text-ink">{title}</h1>
          {children}
        </div>
        {footer}
      </div>
    </div>
  );
}

function Messages({ error, notice }: { error: string; notice: string }) {
  return (
    <>
      {error && <p role="alert" className="mt-4 text-sm text-destructive">{error}</p>}
      {notice && <p role="status" className="mt-4 flex gap-2 text-sm text-ink"><Mail className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />{notice}</p>}
    </>
  );
}

function Field(props: {
  id: string;
  label: string;
  value: string;
  onChange: (v: string) => void;
  type?: string;
  autoComplete?: string;
  required?: boolean;
  minLength?: number;
}) {
  return (
    <label htmlFor={props.id} className="grid gap-1.5 text-sm">
      <span className="text-foreground">{props.label}</span>
      <input
        id={props.id}
        type={props.type ?? "text"}
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
        autoComplete={props.autoComplete}
        required={props.required}
        minLength={props.minLength}
        className="h-11 rounded-xl border border-border-strong bg-background px-3.5 text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary/30"
      />
    </label>
  );
}

function GoogleMark() {
  return (
    <svg viewBox="0 0 24 24" className="size-4" aria-hidden>
      <path fill="#EA4335" d="M12 10.2v3.9h5.5c-.24 1.4-1.7 4.1-5.5 4.1-3.3 0-6-2.7-6-6.1s2.7-6.1 6-6.1c1.9 0 3.2.8 3.9 1.5l2.7-2.6C16.9 3.3 14.7 2.3 12 2.3 6.6 2.3 2.3 6.6 2.3 12s4.3 9.7 9.7 9.7c5.6 0 9.3-3.9 9.3-9.5 0-.6-.1-1.1-.2-1.6H12z" />
    </svg>
  );
}

function GitHubMark() {
  return (
    <svg viewBox="0 0 24 24" className="size-4 fill-current" aria-hidden>
      <path d="M12 .5a11.5 11.5 0 0 0-3.6 22.4c.6.1.8-.3.8-.6v-2c-3.2.7-3.9-1.5-3.9-1.5-.5-1.3-1.3-1.7-1.3-1.7-1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1 1.8 2.8 1.3 3.5 1 .1-.8.4-1.3.7-1.6-2.6-.3-5.3-1.3-5.3-5.7 0-1.3.5-2.3 1.2-3.1-.1-.3-.5-1.5.1-3.1 0 0 1-.3 3.2 1.2a11 11 0 0 1 5.8 0C17.3 4.9 18.3 5.2 18.3 5.2c.6 1.6.2 2.8.1 3.1.8.8 1.2 1.8 1.2 3.1 0 4.4-2.7 5.4-5.3 5.7.4.4.8 1.1.8 2.2v3.2c0 .3.2.7.8.6A11.5 11.5 0 0 0 12 .5z" />
    </svg>
  );
}
