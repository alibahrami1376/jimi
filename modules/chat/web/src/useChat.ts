import { ModuleRequestError, useOpenRequest } from "@jimi/web-sdk";
import { useCallback, useEffect, useEffectEvent, useRef, useState } from "react";

import {
  createConversation,
  deleteConversation,
  getDefaultSettings,
  getThread,
  listConversations,
  putDefaultSettings,
  putSettings,
  renameConversation,
  sendMessage,
  type ChatSettings,
  type Conversation,
  type Message,
} from "./api";

const ELSEWHERE_MS = 2000;

export type SendProblem = "sendFailed" | "stillAnswering" | "tooLong";

function sendProblem(error: unknown): SendProblem {
  const status = error instanceof ModuleRequestError ? error.status : 0;
  if (status === 409) return "stillAnswering";
  return status === 422 ? "tooLong" : "sendFailed";
}

/** The conversations, the messages of the ones that were opened, and the replies on their way. */
export function useChat() {
  const [conversations, setConversations] = useState<Conversation[] | null>(null);
  const [listFailed, setListFailed] = useState(false);
  /** `null` is a new conversation, which is created with its first message. */
  const [selected, setSelected] = useState<string | null>(null);
  /** Stays the same while an empty page becomes a conversation, so nothing typed is lost. */
  const [fresh, setFresh] = useState<{ count: number; id: string | null }>({ count: 0, id: null });
  const [threads, setThreads] = useState<Record<string, Message[]>>({});
  const [settings, setSettings] = useState<Record<string, ChatSettings>>({});
  /** What a new conversation starts with. */
  const [defaults, setDefaults] = useState<ChatSettings | null>(null);
  const [failedThread, setFailedThread] = useState<string | null>(null);
  /** Conversations whose reply is arriving in this window. */
  const [live, setLive] = useState<ReadonlySet<string>>(new Set());
  const connections = useRef(new Set<AbortController>());

  const loadList = useCallback(async () => {
    try {
      setConversations(await listConversations());
      setListFailed(false);
    } catch {
      setListFailed(true);
    }
  }, []);

  const loadDefaults = useCallback(() => {
    getDefaultSettings().then(setDefaults, () => undefined);
  }, []);

  const loadThread = useCallback(async (id: string) => {
    try {
      const thread = await getThread(id);
      setThreads((all) => ({ ...all, [id]: thread.messages }));
      setSettings((all) => ({ ...all, [id]: thread.settings }));
      setFailedThread((failed) => (failed === id ? null : failed));
    } catch {
      setFailedThread(id);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- sets state only after the call
    void loadList();
    loadDefaults();
  }, [loadList, loadDefaults]);

  // Closing the page closes its connections, and the server then stops those replies.
  useEffect(() => {
    const open = connections.current;
    return () => {
      for (const connection of open) connection.abort();
    };
  }, []);

  // A reply that another window asked for does not arrive here, so look again until it ends.
  const messages = selected === null ? [] : threads[selected];
  const elsewhere =
    selected !== null && !live.has(selected) && messages?.at(-1)?.state === "answering";
  useEffect(() => {
    if (!elsewhere) return;
    const timer = setInterval(() => void loadThread(selected), ELSEWHERE_MS);
    return () => {
      clearInterval(timer);
    };
  }, [elsewhere, selected, loadThread]);

  function open(id: string | null) {
    setFresh(({ count }) => ({ count: count + 1, id: null }));
    setSelected(id);
    if (id !== null && !live.has(id)) void loadThread(id);
  }

  // A click on the Home card.
  const request = useOpenRequest();
  const openRequested = useEffectEvent((id: string) => {
    open(id);
    void loadList();
  });
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the request comes from outside
    if (request) openRequested(request.target);
  }, [request]);

  async function create(): Promise<string> {
    const { id, settings: copied } = await createConversation();
    setThreads((all) => ({ ...all, [id]: [] }));
    setSettings((all) => ({ ...all, [id]: copied }));
    setFresh((old) => ({ ...old, id }));
    // Unless the user has opened another conversation in the meantime.
    setSelected((current) => current ?? id);
    return id;
  }

  /** A new conversation is created for its settings, if it has no message yet. */
  async function saveSettings(changed: ChatSettings) {
    const id = selected ?? (await create());
    const saved = await putSettings(id, changed);
    setSettings((all) => ({ ...all, [id]: saved }));
    if (selected === null) void loadList();
  }

  async function saveDefaults(changed: ChatSettings) {
    setDefaults(await putDefaultSettings(changed));
  }

  /** Resolves once the server has the message, or with the reason why it does not. */
  async function send(text: string): Promise<SendProblem | null> {
    let id = selected;
    const connection = new AbortController();
    connections.current.add(connection);
    const change = (update: (messages: Message[]) => Message[]) => {
      setThreads((all) => (id === null ? all : { ...all, [id]: update(all[id] ?? []) }));
    };
    const changeReply = (update: (reply: Message) => Message) => {
      change((all) => all.map((message, i) => (i === all.length - 1 ? update(message) : message)));
    };

    try {
      if (id === null) {
        id = await create();
      }
      const answered = id;
      const events = sendMessage(answered, text, connection.signal);
      const first = await events.next();
      if (first.done || first.value.type !== "start") throw new Error("no reply was started");
      const { message, reply } = first.value;
      change((all) => [...all, message, reply]);
      setLive((all) => new Set(all).add(answered));
      void loadList();

      void (async () => {
        let ended = false;
        try {
          for await (const event of events) {
            if (event.type === "delta") {
              changeReply((last) => ({ ...last, text: last.text + event.text }));
            } else if (event.type === "end") {
              ended = true;
              changeReply(() => event.reply);
              break;
            }
          }
        } catch {
          // The connection to Jimi was lost, which is handled like an early end.
        }
        if (!ended) changeReply((last) => ({ ...last, state: "interrupted" }));
        connections.current.delete(connection);
        setLive((all) => new Set([...all].filter((other) => other !== answered)));
      })();
      return null;
    } catch (error) {
      connections.current.delete(connection);
      void loadList();
      return sendProblem(error);
    }
  }

  async function rename(id: string, title: string) {
    const renamed = await renameConversation(id, title);
    setConversations((all) => all?.map((old) => (old.id === id ? renamed : old)) ?? null);
  }

  async function remove(id: string) {
    await deleteConversation(id);
    setConversations((all) => all?.filter((old) => old.id !== id) ?? null);
    setSelected((current) => (current === id ? null : current));
  }

  return {
    conversations,
    listFailed,
    loadList,
    selected,
    pageKey: selected === fresh.id ? `new ${String(fresh.count)}` : (selected ?? ""),
    open,
    messages,
    /** Of the open conversation, or of the one that would start now. `null` until loaded. */
    settings: selected === null ? defaults : (settings[selected] ?? null),
    loadDefaults,
    saveSettings,
    saveDefaults,
    threadFailed: selected !== null && failedThread === selected,
    isLive: selected !== null && live.has(selected),
    elsewhere,
    send,
    rename,
    remove,
  };
}
