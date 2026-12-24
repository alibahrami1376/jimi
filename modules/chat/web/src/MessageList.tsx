import { Alert, Spinner } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { memo, useLayoutEffect, useRef } from "react";

import { ID, type Message, type Usage } from "./api";
import { Markdown } from "./Markdown";

const NEAR_END_PX = 40;

function ReplyEnd({ reply, live }: { reply: Message; live: boolean }) {
  const text = useModuleText(ID);
  const { state, error, cut_short: cutShort } = reply;
  if (state === "answering") {
    return <Spinner label={text(live ? "answering" : "answeringElsewhere")} />;
  }
  if (state === "failed") return <Alert>{text(`error.${error ?? "internal"}`)}</Alert>;
  if (state === "interrupted") return <Alert>{text("interrupted")}</Alert>;
  const note =
    state === "stopped"
      ? "stopped"
      : cutShort
        ? "cutShort"
        : reply.text.trim()
          ? null
          : "emptyReply";
  return note && <p className="text-caption text-muted-foreground">{text(note)}</p>;
}

function UsageLine({ usage }: { usage: Usage }) {
  const text = useModuleText(ID);
  const tokens = (count: number | null) => ({
    tokens: count?.toLocaleString("en") ?? text("usage.unknown"),
  });
  const { duration_ms: duration } = usage;
  return (
    <p className="flex flex-wrap gap-x-4 text-caption text-muted-foreground">
      {/* Each part keeps its own order, also inside a right-to-left page. */}
      <span dir="auto">
        {duration === null
          ? text("usage.timeUnknown")
          : text("usage.time", { seconds: (duration / 1000).toFixed(1) })}
      </span>
      <span dir="auto">{text("usage.input", tokens(usage.input_tokens))}</span>
      <span dir="auto">{text("usage.output", tokens(usage.output_tokens))}</span>
    </p>
  );
}

const MessageItem = memo(function MessageItem({
  message,
  live,
}: {
  message: Message;
  live: boolean;
}) {
  const text = useModuleText(ID);
  if (message.role === "user") {
    return (
      <li className="ms-auto max-w-[85%] rounded-lg bg-accent px-4 py-2 text-accent-foreground">
        <span className="sr-only">{text("you")}</span>
        {/* Each line takes its own direction. */}
        <p className="text-start wrap-anywhere whitespace-pre-wrap [unicode-bidi:plaintext]">
          {message.text}
        </p>
      </li>
    );
  }
  return (
    <li className="grid gap-item">
      <span className="sr-only">{text("model")}</span>
      <Markdown text={message.text} />
      <ReplyEnd reply={message} live={live} />
      {message.usage && <UsageLine usage={message.usage} />}
    </li>
  );
});

/** Follows the end of the conversation, unless the reader has scrolled up. */
export function MessageList({ messages, live }: { messages: Message[]; live: boolean }) {
  const text = useModuleText(ID);
  const box = useRef<HTMLDivElement>(null);
  const atEnd = useRef(true);
  const count = messages.length;

  useLayoutEffect(() => {
    atEnd.current = true; // a new message, or another conversation
  }, [count]);

  useLayoutEffect(() => {
    if (box.current && atEnd.current) box.current.scrollTop = box.current.scrollHeight;
  }, [messages]);

  return (
    <div
      ref={box}
      tabIndex={0}
      // "relative" keeps the hidden names below from making the whole window scroll.
      className="relative min-h-0 flex-1 overflow-y-auto -outline-offset-2"
      onScroll={({ currentTarget: { scrollHeight, scrollTop, clientHeight } }) => {
        atEnd.current = scrollHeight - scrollTop - clientHeight < NEAR_END_PX;
      }}
    >
      <ol
        role="log"
        aria-label={text("thread")}
        aria-busy={live}
        className="mx-auto grid max-w-3xl gap-section p-section"
      >
        {messages.map((message) => (
          <MessageItem key={message.id} message={message} live={live} />
        ))}
      </ol>
    </div>
  );
}
