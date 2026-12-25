import { Alert, Button, EmptyState, Spinner } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { useCallback, useRef, useState } from "react";

import { ID, stopAnswer } from "./api";
import { Composer } from "./Composer";
import { ConversationList } from "./ConversationList";
import { MessageList } from "./MessageList";
import { SentPanel, type View } from "./SentPanel";
import { ThreadHeader } from "./ThreadHeader";
import { useChat } from "./useChat";
import { useModel } from "./useModel";

export function ChatPage() {
  const text = useModuleText(ID);
  const page = useRef<HTMLDivElement>(null);
  const chat = useChat();
  const model = useModel(page);
  const { selected, messages } = chat;
  const [panel, setPanel] = useState<{ view: View; reply: number | null } | null>(null);
  const opener = useRef<Element | null>(null);

  const openPanel = useCallback((view: View, reply: number | null) => {
    opener.current = document.activeElement;
    setPanel({ view, reply });
  }, []);
  const showSent = useCallback(
    (reply: number) => {
      openPanel("sent", reply);
    },
    [openPanel],
  );

  return (
    <div ref={page} className="relative flex h-full max-md:flex-col">
      <ConversationList
        conversations={chat.conversations}
        failed={chat.listFailed}
        selected={selected}
        onOpen={chat.open}
        onRetry={() => void chat.loadList()}
      />
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <ThreadHeader
          key={`header ${selected ?? ""}`}
          conversation={chat.conversations?.find(({ id }) => id === selected)}
          model={model}
          onRename={async (title) => {
            if (selected !== null) await chat.rename(selected, title);
          }}
          onDelete={async () => {
            if (selected !== null) await chat.remove(selected);
          }}
          onShowSent={() => {
            openPanel(messages?.length ? "sent" : "settings", null);
          }}
        />
        {messages && messages.length > 0 ? (
          <MessageList
            key={`messages ${selected ?? ""}`}
            messages={messages}
            live={chat.isLive}
            onShowSent={showSent}
          />
        ) : (
          <div className="min-h-0 flex-1 overflow-y-auto p-section">
            {messages && <EmptyState title={text("empty")} />}
            {!messages && !chat.threadFailed && <Spinner label={text("loading")} />}
          </div>
        )}
        {chat.threadFailed && selected !== null && (
          <Alert
            className="mx-section mb-section"
            action={
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  chat.open(selected);
                }}
              >
                {text("retry")}
              </Button>
            }
          >
            {text("threadFailed")}
          </Alert>
        )}
        <Composer
          model={model}
          historyLimit={chat.settings?.history_limit ?? null}
          answering={chat.isLive || chat.elsewhere}
          onSend={chat.send}
          onStop={() => {
            // If this fails, the reply simply goes on and Stop can be pressed again.
            if (selected !== null) stopAnswer(selected).catch(() => undefined);
          }}
        />
      </div>
      {panel && messages && (
        <SentPanel
          key={`panel ${chat.pageKey}`}
          conversation={selected}
          messages={messages}
          model={model}
          settings={chat.settings}
          view={panel.view}
          onView={(view) => {
            setPanel({ ...panel, view });
          }}
          replyId={panel.reply}
          onChoose={(reply) => {
            setPanel({ ...panel, reply });
          }}
          onSave={chat.saveSettings}
          onSaveDefaults={chat.saveDefaults}
          onClose={() => {
            setPanel(null);
            if (opener.current instanceof HTMLElement) opener.current.focus();
          }}
        />
      )}
    </div>
  );
}
