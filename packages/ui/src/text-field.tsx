import { useId, type ComponentProps, type ReactNode } from "react";

import { cn } from "./cn";

const FIELD = "w-full rounded-md border border-input bg-card px-3 py-1.5";

interface TextFieldProps extends ComponentProps<"input"> {
  label: string;
  hint?: ReactNode;
}

/** A one-line text field with its label, and a hint that is read out with it. */
export function TextField({ label, hint, className, ...props }: TextFieldProps) {
  const id = useId();
  return (
    <div className={cn("grid gap-1", className)}>
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      <input
        id={id}
        className={FIELD}
        aria-describedby={hint === undefined ? undefined : `${id}-hint`}
        {...props}
      />
      {hint !== undefined && (
        <p id={`${id}-hint`} className="text-caption text-muted-foreground">
          {hint}
        </p>
      )}
    </div>
  );
}

/** Grows with its text. Give it an `aria-label` or a label. */
export function TextArea({ className, ...props }: ComponentProps<"textarea">) {
  return (
    <textarea
      className={cn(FIELD, "field-sizing-content max-h-60 resize-none", className)}
      {...props}
    />
  );
}
