import { DocsSidebar } from "./docs-sidebar";

export default function DocsLayout({ children }: LayoutProps<"/docs">) {
  return (
    <div className="mx-auto grid max-w-6xl gap-10 px-5 pt-12 lg:grid-cols-[14rem_1fr]">
      <aside className="lg:sticky lg:top-24 lg:h-[calc(100dvh-7rem)] lg:overflow-y-auto">
        <DocsSidebar />
      </aside>
      <div className="min-w-0 pb-10">{children}</div>
    </div>
  );
}
