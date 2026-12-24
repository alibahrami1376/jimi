import { RadioGroup as RadioGroupPrimitive } from "radix-ui";
import { useId, type ComponentProps, type ReactNode } from "react";

import { cn } from "./cn";

export function RadioGroup({
  className,
  ...props
}: ComponentProps<typeof RadioGroupPrimitive.Root>) {
  return <RadioGroupPrimitive.Root className={cn("grid gap-item", className)} {...props} />;
}

export function RadioItem({ value, children }: { value: string; children: ReactNode }) {
  const id = useId();
  return (
    <div className="flex items-center gap-3">
      <RadioGroupPrimitive.Item
        id={id}
        value={value}
        className="flex size-5 shrink-0 items-center justify-center rounded-full border border-input bg-card data-[state=checked]:border-primary"
      >
        <RadioGroupPrimitive.Indicator className="size-2.5 rounded-full bg-primary" />
      </RadioGroupPrimitive.Item>
      <label htmlFor={id}>{children}</label>
    </div>
  );
}
