import { Alert, Spinner } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { memo, useLayoutEffect, useRef } from "react";

import { ID, type Message } from "./api";
import { Markdown } from "./Markdown";
import { RunLine } from "./RunLine";

const NEAR_END_PX = 40;

function ReplyEnd({ reply, live }: { reply: Message; live: boolean }) {
  const text = useModuleText(ID);
  const { state, error, cut_short: cutShort } = reply;
  if (state === "answering") {
    return <Spinner label={text(live ? "answering" : "answeringElsewhere")} />;
  }
  if (state === "failed") {
    const options = (reply.refused_options ?? []).map((one) => text(`option.${one}`)).join(", ");
    return <Alert>{text(`error.${error ?? "internal"}`, { options })}</Alert>;
  }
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

const MessageItem = memo(function MessageItem({
  message,
  live,
  onShowSent,
}: {
  message: Message;
  live: boolean;
  onShowSent: (reply: number) => void;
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
      {message.run && (
        <RunLine
          run={message.run}
          onShowSent={() => {
            onShowSent(message.id);
          }}
        />
      )}
    </li>
  );
});

/** Follows the end of the conversation, unless the reader has scrolled up. */
export function MessageList({
  messages,
  live,
  onShowSent,
}: {
  messages: Message[];
  live: boolean;
  /** Must stay the same function, or every message is drawn again with each piece of a reply. */
  onShowSent: (reply: number) => void;
}) {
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
          <MessageItem key={message.id} message={message} live={live} onShowSent={onShowSent} />
        ))}
      </ol>
    </div>
  );
}
