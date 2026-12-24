import type { ReactNode } from "react";

/** The frame every page uses: one width, one heading style. */
export function Page({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mx-auto grid max-w-3xl gap-section p-page">
      <h1 className="text-title font-semibold">{title}</h1>
      {children}
    </div>
  );
}
