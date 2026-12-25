import { Button } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { ChevronRight } from "lucide-react";

import { ID, type Run } from "./api";

/** Time and tokens of a reply, in one line that opens to show everything about its run. */
export function RunLine({ run, onShowSent }: { run: Run; onShowSent: () => void }) {
  const text = useModuleText(ID);
  const time = (ms: number | null) =>
    ms === null ? null : text("run.seconds", { seconds: (ms / 1000).toFixed(1) });
  const count = (tokens: number | null) => tokens?.toLocaleString("en") ?? null;
  const short = (tokens: number | null) => ({ tokens: count(tokens) ?? text("run.unknownShort") });

  const details: [name: string, value: string | null][] = [
    ["model", run.model],
    ["connection", text(`run.connection.${run.connection}`)],
    [
      "address",
      run.address ?? text(run.connection === "test" ? "run.addressNone" : "run.addressOwn"),
    ],
    ["status", text(`run.status.${run.status}`)],
    ...(run.error === null ? [] : [["error", text(`error.${run.error}`)] as [string, string]]),
    [
      "started",
      new Date(run.started_at).toLocaleString("en", { dateStyle: "medium", timeStyle: "medium" }),
    ],
    ["total", time(run.duration_ms)],
    ["first", time(run.first_chunk_ms)],
    ["input", count(run.input_tokens)],
    ["output", count(run.output_tokens)],
    ["finish", run.finish_reason],
  ];

  return (
    <details
      className="group text-caption text-muted-foreground"
      onToggle={({ currentTarget }) => {
        // Under the last reply it would otherwise open out of sight.
        if (currentTarget.open) currentTarget.scrollIntoView({ block: "nearest" });
      }}
    >
      {/* Each part keeps its own order, also inside a right-to-left page. */}
      <summary className="flex w-fit cursor-pointer list-none flex-wrap items-center gap-x-4 rounded-sm hover:text-foreground">
        <span className="flex items-center gap-1">
          <ChevronRight
            aria-hidden
            className="size-3.5 group-open:rotate-90 rtl:not-group-open:-scale-x-100"
          />
          <span className="sr-only">{text("run.details")}</span>
          <span dir="auto">{time(run.duration_ms) ?? text("run.timeUnknown")}</span>
        </span>
        <span dir="auto">{text("run.inputShort", short(run.input_tokens))}</span>
        <span dir="auto">{text("run.outputShort", short(run.output_tokens))}</span>
      </summary>
      <dl className="mt-2 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 rounded-lg border border-border p-3">
        {details.map(([name, value]) => (
          <div key={name} className="contents">
            <dt>{text(`run.${name}`)}</dt>
            <dd className="wrap-anywhere text-foreground">
              <bdi>{value ?? text("run.unknown")}</bdi>
            </dd>
          </div>
        ))}
      </dl>
      <Button variant="outline" size="sm" className="mt-2" onClick={onShowSent}>
        {text("sent.show")}
      </Button>
    </details>
  );
}
