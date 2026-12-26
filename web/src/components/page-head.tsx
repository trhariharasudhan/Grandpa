export function PageHead({ title, lead, children }: { title: string; lead?: string; children?: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-6xl px-5 pb-10 pt-16 md:pt-20">
      <h1 className="max-w-3xl text-4xl font-medium leading-[1.08] md:text-5xl">{title}</h1>
      {lead && <p className="mt-5 max-w-2xl text-lg text-muted-foreground">{lead}</p>}
      {children}
    </div>
  );
}
