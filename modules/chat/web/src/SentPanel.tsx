import { Alert, Badge, Button, Spinner } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { getSent, ID, type Message, type RequestField, type Sent } from "./api";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid gap-item">
      <h3 className="font-semibold">{title}</h3>
      {children}
    </section>
  );
}

/** One line that opens to show the whole text. Closed lines hold little, so many are cheap. */
function TextItem({ label, note, children }: { label: string; note?: string; children: string }) {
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

function FieldList({ fields, sent }: { fields: RequestField[]; sent: boolean }) {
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

function RequestJson({ body }: { body: unknown }) {
  const text = useModuleText(ID);
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState<"copied" | "copyFailed" | null>(null);
  return (
    <details
      onToggle={({ currentTarget }) => {
        setOpen(currentTarget.open);
      }}
    >
      <summary className="w-fit cursor-pointer rounded-sm">{text("sent.showJson")}</summary>
      {open && (
        <div className="mt-2 grid gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                navigator.clipboard.writeText(JSON.stringify(body, null, 2)).then(
                  () => {
                    setCopied("copied");
                  },
                  () => {
                    setCopied("copyFailed");
                  },
                );
              }}
            >
              {text("sent.copy")}
            </Button>
            <span role="status" className="text-caption text-muted-foreground">
              {copied && text(`sent.${copied}`)}
            </span>
          </div>
          <pre
            dir="ltr"
            tabIndex={0}
            className="max-h-96 overflow-auto rounded-md border border-border bg-muted p-3 text-caption wrap-anywhere whitespace-pre-wrap"
          >
            {JSON.stringify(body, null, 2)}
          </pre>
        </div>
      )}
    </details>
  );
}

function Details({ sent, reply, messages }: { sent: Sent; reply: Message; messages: Message[] }) {
  const text = useModuleText(ID);
  const byId = new Map(messages.map((message, i) => [message.id, { message, number: i + 1 }]));
  const label = (id: number) => {
    const found = byId.get(id);
    const who = text(found?.message.role === "user" ? "you" : "model");
    return { number: found?.number ?? 0, who };
  };
  const { request } = sent;
  const missing = () => {
    if (reply.state === "answering") return "sent.wait";
    if (!reply.run) return "sent.noCall";
    return reply.run.connection === "test" ? "sent.test" : "sent.fieldsNotRecorded";
  };

  return (
    <>
      <Section title={text("sent.history")}>
        {!sent.recorded && <Alert>{text("sent.notRecorded")}</Alert>}
        {/* It starts with a number, which has no direction of its own. */}
        <p dir="auto" className="rtl:text-right">
          {text(sent.sent.length === 1 ? "sent.one" : "sent.range", {
            count: sent.sent.length,
            first: label(sent.sent[0] ?? 0).number,
            last: label(sent.sent.at(-1) ?? 0).number,
          })}
        </p>
        {sent.system_prompt && (
          <TextItem label={text("sent.system")}>{sent.system_prompt}</TextItem>
        )}
        <ol className="grid gap-2">
          {sent.sent.map((id) => {
            const message = byId.get(id)?.message;
            const partial =
              message?.state === "stopped" ||
              message?.state === "failed" ||
              message?.state === "interrupted";
            return (
              message && (
                <li key={id} className="min-w-0">
                  <TextItem
                    label={text(partial ? "sent.partialItem" : "sent.item", label(id))}
                    {...(partial && { note: text("sent.partial") })}
                  >
                    {message.text}
                  </TextItem>
                </li>
              )
            );
          })}
        </ol>
        {sent.left_out.length > 0 && (
          <div>
            <h4 className="font-medium">{text("sent.leftOut")}</h4>
            <ul className="list-disc ps-5 text-muted-foreground">
              {sent.left_out.map(({ id, reason }) => (
                <li key={id}>
                  {text("sent.item", label(id))}: {text(`sent.reason.${reason}`)}
                </li>
              ))}
            </ul>
          </div>
        )}
      </Section>

      <Section title={text("sent.fields")}>
        {request ? (
          <>
            <p>
              {text("sent.path")} <code dir="ltr">{request.path}</code>
            </p>
            <FieldList fields={request.fields} sent />
          </>
        ) : (
          <p className="text-muted-foreground">{text(missing())}</p>
        )}
      </Section>
      {request && (
        <>
          <Section title={text("sent.notSent")}>
            <p className="text-muted-foreground">{text("sent.notSentText")}</p>
            <FieldList fields={request.not_sent} sent={false} />
          </Section>
          <Section title={text("sent.json")}>
            {request.body === null ? (
              <p className="text-muted-foreground">{text("sent.jsonUnknown")}</p>
            ) : (
              <RequestJson body={request.body} />
            )}
          </Section>
        </>
      )}
    </>
  );
}

/** Reads again when the reply ends, because it then has more to show. */
function useSent(conversation: string, reply: number | undefined, answering: boolean) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; sent: Sent | null } | null>(null);
  const key = `${conversation} ${String(reply)} ${String(answering)} ${String(attempt)}`;

  useEffect(() => {
    if (reply === undefined) return;
    getSent(conversation, reply).then(
      (sent) => {
        setResult({ key, sent });
      },
      () => {
        setResult({ key, sent: null });
      },
    );
  }, [conversation, reply, key]);

  const loaded = result?.key === key;
  return {
    loaded,
    sent: loaded ? result.sent : null,
    retry: () => {
      setAttempt((count) => count + 1);
    },
  };
}

interface SentPanelProps {
  conversation: string;
  messages: Message[];
  /** `null` follows the latest reply. */
  replyId: number | null;
  onChoose: (reply: number | null) => void;
  onClose: () => void;
}

/** Shows what went out to the model for one reply. */
export function SentPanel({ conversation, messages, replyId, onChoose, onClose }: SentPanelProps) {
  const text = useModuleText(ID);
  const heading = useRef<HTMLHeadingElement>(null);

  const replies = messages.filter(({ role }) => role === "assistant");
  const at = replyId === null ? replies.length - 1 : replies.findIndex(({ id }) => id === replyId);
  const reply = replies[at];
  const { loaded, sent, retry } = useSent(conversation, reply?.id, reply?.state === "answering");

  // Opened from below the conversation, or for another reply: start at the top.
  useEffect(() => {
    heading.current?.focus();
  }, [replyId]);

  const step = (to: Message | undefined) => ({
    disabled: !to,
    onClick: () => {
      if (to) onChoose(to === replies.at(-1) ? null : to.id);
    },
  });

  return (
    <aside
      aria-label={text("sent.title")}
      className="absolute inset-0 z-10 flex flex-col bg-background lg:static lg:w-[26rem] lg:shrink-0 lg:border-s"
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
    >
      <header className="flex items-center gap-2 border-b px-section py-3">
        <h2
          ref={heading}
          tabIndex={-1}
          className="min-w-0 flex-1 truncate text-heading font-semibold outline-none"
        >
          {text("sent.title")}
        </h2>
        <Button
          variant="ghost"
          size="icon"
          title={text("sent.close")}
          aria-label={text("sent.close")}
          onClick={onClose}
        >
          <X aria-hidden className="size-4" />
        </Button>
      </header>
      <div className="grid min-h-0 flex-1 content-start gap-section overflow-y-auto p-section">
        {reply && (
          <div className="flex items-center gap-2">
            <p className="flex-1">
              {text("sent.for", { number: messages.indexOf(reply) + 1 })}{" "}
              {at === replies.length - 1 && <Badge>{text("sent.latest")}</Badge>}
            </p>
            <Button
              variant="outline"
              size="icon"
              title={text("sent.previous")}
              aria-label={text("sent.previous")}
              {...step(replies[at - 1])}
            >
              <ChevronLeft aria-hidden className="size-4 rtl:-scale-x-100" />
            </Button>
            <Button
              variant="outline"
              size="icon"
              title={text("sent.next")}
              aria-label={text("sent.next")}
              {...step(replies[at + 1])}
            >
              <ChevronRight aria-hidden className="size-4 rtl:-scale-x-100" />
            </Button>
          </div>
        )}
        {!reply && <p className="text-muted-foreground">{text("sent.none")}</p>}
        {reply && !loaded && <Spinner label={text("loading")} />}
        {loaded && !sent && (
          <Alert
            action={
              <Button variant="outline" size="sm" onClick={retry}>
                {text("retry")}
              </Button>
            }
          >
            {text("sent.failed")}
          </Alert>
        )}
        {reply && sent && (
          <Details key={reply.id} sent={sent} reply={reply} messages={messages} />
        )}
      </div>
    </aside>
  );
}
