import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-6xl px-5 py-32">
      <p className="text-sm text-muted-foreground">404</p>
      <h1 className="mt-3 text-5xl font-medium">This page isn&apos;t here.</h1>
      <p className="mt-4 max-w-xl text-lg text-muted-foreground">The address may be old or mistyped.</p>
      <div className="mt-8 flex flex-wrap gap-3">
        <Link href="/" className="rounded-full bg-btn text-btn-ink transition-[background,color,box-shadow] hover:bg-violet hover:text-white hover:shadow-[0_16px_40px_-14px_rgba(98,68,197,0.8)] px-5 py-3 font-medium ">Go to the home page</Link>
        <Link href="/docs/" className="rounded-full border border-border-strong bg-card text-ink transition-colors hover:border-primary hover:text-primary px-5 py-3">Read the docs</Link>
      </div>
    </div>
  );
}
