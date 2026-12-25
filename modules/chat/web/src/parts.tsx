import { useModuleText } from "@jimi/web-sdk";
import { useState, type ReactNode } from "react";

import { ID, type LeftOut, type Message, type RequestField } from "./api";

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid gap-item">
      <h3 className="font-semibold">{title}</h3>
      {children}
    </section>
  );
}

/** One line that opens to show the whole text. Closed lines hold little, so many are cheap. */
export function TextItem({ label, note, children }: { label: string; note?: string; children: string }) {
  const [open, setOpen] = useState(false);
  return (
    <details
      className="rounded-md border border-border [contain-intrinsic-size:auto_2.25rem] [content-visibility:auto]"
      onToggle={({ currentTarget }) => {
        setOpen(currentTarget.open);
      }}
    >
      <summary className="cursor-pointer truncate rounded-md px-3 py-1.5 -outline-offset-2 hover:bg-muted">
        <bdi className="font-medium">{label}</bdi>{" "}
        {!open && <bdi className="text-muted-foreground">{children.slice(0, 120)}</bdi>}
      </summary>
      {open && (
        <div className="grid gap-2 border-t px-3 py-2">
          {note && <p className="text-caption text-muted-foreground">{note}</p>}
          <p className="wrap-anywhere whitespace-pre-wrap [unicode-bidi:plaintext]">{children}</p>
        </div>
      )}
    </details>
  );
}

export function FieldList({ fields, sent }: { fields: RequestField[]; sent: boolean }) {
  const text = useModuleText(ID);
  return (
    <dl className="grid gap-2">
      {fields.map(({ name, meaning, value }) => (
        <div key={name} className="rounded-md border border-border px-3 py-2">
          <dt className="flex flex-wrap items-baseline justify-between gap-x-4">
            <code dir="ltr" className="wrap-anywhere">
              {name}
            </code>
            {sent && (
              <code dir="ltr" className="font-semibold wrap-anywhere">
                {JSON.stringify(value)}
              </code>
            )}
          </dt>
          <dd className="text-caption text-muted-foreground">
            {text(`field.${meaning ?? "unknown"}`)}
          </dd>
        </div>
      ))}
    </dl>
  );
}

/** Messages that were left out, with neighbours that have the same reason in one line. */
export function LeftOutList({ items, messages }: { items: LeftOut[]; messages: Message[] }) {
  const text = useModuleText(ID);
  const numbers = new Map(messages.map(({ id }, i) => [id, i + 1]));
  const groups: { first: number; last: number; reason: LeftOut["reason"] }[] = [];
  for (const { id, reason } of items) {
    const number = numbers.get(id);
    if (number === undefined) continue;
    const group = groups.at(-1);
    if (group?.reason === reason && group.last === number - 1) group.last = number;
    else groups.push({ first: number, last: number, reason });
  }
  if (groups.length === 0) return null;
  return (
    <div>
      <h4 className="font-medium">{text("sent.leftOut")}</h4>
      <ul className="list-disc ps-5 text-muted-foreground">
        {groups.map(({ first, last, reason }) => (
          <li key={first}>
            {text(first === last ? "sent.leftOutOne" : "sent.leftOutRange", { first, last })}{" "}
            {text(`sent.reason.${reason}`)}
          </li>
        ))}
      </ul>
    </div>
  );
}
