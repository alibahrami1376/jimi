import { Alert, Badge, Button, cn, Spinner } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import {
  getSent,
  ID,
  type ChatSettings,
  type Message,
  type ModelState,
  type Sent,
} from "./api";
import { FieldList, LeftOutList, Section, TextItem } from "./parts";
import { SettingsForm } from "./SettingsForm";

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
        <LeftOutList items={sent.left_out} messages={messages} />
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
function useSent(conversation: string | null, reply: number | undefined, answering: boolean) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; sent: Sent | null } | null>(null);
  const key = `${conversation ?? ""} ${String(reply)} ${String(answering)} ${String(attempt)}`;

  useEffect(() => {
    if (conversation === null || reply === undefined) return;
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

export type View = "sent" | "settings";

interface SentPanelProps {
  /** `null` for one that has not started. */
  conversation: string | null;
  messages: Message[];
  model: ModelState | null;
  settings: ChatSettings | null;
  view: View;
  onView: (view: View) => void;
  /** `null` follows the latest reply. */
  replyId: number | null;
  onChoose: (reply: number | null) => void;
  onSave: (settings: ChatSettings) => Promise<void>;
  onSaveDefaults: (settings: ChatSettings) => Promise<void>;
  onClose: () => void;
}

/** Shows what went out to the model for one reply, and sets what goes out next. */
export function SentPanel({
  conversation,
  messages,
  model,
  settings,
  view,
  onView,
  replyId,
  onChoose,
  onSave,
  onSaveDefaults,
  onClose,
}: SentPanelProps) {
  const text = useModuleText(ID);
  const heading = useRef<HTMLHeadingElement>(null);

  const replies = messages.filter(({ role }) => role === "assistant");
  const chosen = replies.findIndex(({ id }) => id === replyId);
  const at = chosen === -1 ? replies.length - 1 : chosen;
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
      <div role="group" aria-label={text("sent.view")} className="flex gap-2 border-b px-section py-2">
        {(["sent", "settings"] as const).map((one) => (
          <Button
            key={one}
            size="sm"
            variant={view === one ? "primary" : "ghost"}
            aria-pressed={view === one}
            onClick={() => {
              onView(one);
            }}
          >
            {text(`sent.view.${one}`)}
          </Button>
        ))}
      </div>
      {/* Hidden and not removed, so that a look at a reply does not lose unsaved changes. */}
      <div hidden={view !== "settings"} className="min-h-0 flex-1 overflow-y-auto p-section">
        {settings ? (
          <SettingsForm
            conversation={conversation}
            messages={messages}
            model={model}
            saved={settings}
            shown={view === "settings"}
            onSave={onSave}
            onSaveDefaults={onSaveDefaults}
          />
        ) : (
          <Spinner label={text("loading")} />
        )}
      </div>
      <div
        hidden={view !== "sent"}
        className={cn(
          "min-h-0 flex-1 content-start gap-section overflow-y-auto p-section",
          view === "sent" && "grid",
        )}
      >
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
