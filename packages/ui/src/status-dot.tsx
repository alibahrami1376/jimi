import { cn } from "./cn";

const TONES = {
  neutral: "bg-muted-foreground",
  success: "bg-success",
  destructive: "bg-destructive",
};

/** Decorative. Always put the state in words next to it. */
export function StatusDot({ tone }: { tone: keyof typeof TONES }) {
  return <span aria-hidden className={cn("inline-block size-2.5 rounded-full", TONES[tone])} />;
}
