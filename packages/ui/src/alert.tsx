import { TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "./cn";

interface AlertProps {
  children: ReactNode;
  action?: ReactNode;
  className?: string;
}

/** Something went wrong. Read out as soon as it appears. */
export function Alert({ children, action, className }: AlertProps) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-wrap items-center gap-item rounded-lg border border-destructive bg-card p-4",
        className,
      )}
    >
      <TriangleAlert aria-hidden className="size-5 shrink-0 text-destructive" />
      <div className="min-w-0 flex-1 basis-48">{children}</div>
      {action}
    </div>
  );
}
