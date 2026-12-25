import { callModule, streamModule } from "@jimi/web-sdk";

export const ID = "chat";

export interface Conversation {
  id: string;
  /** Empty until the first message or a rename. */
  title: string;
}

/** The record of the model call behind a reply. `null` is unknown. */
export interface Run {
  connection: string;
  model: string;
  /** Only for a custom address. */
  address: string | null;
  status: "completed" | "failed" | "cancelled" | "interrupted";
  error: string | null;
  started_at: string;
  duration_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  first_chunk_ms: number | null;
  finish_reason: string | null;
}

export interface RequestField {
  /** In the provider's own words. */
  name: string;
  /** The same word for every provider. `null` if not known. */
  meaning: string | null;
  value: unknown;
}

/** What went out to get one reply. */
export interface Sent {
  /** False for a reply from before this was recorded. */
  recorded: boolean;
  system_prompt: string | null;
  /** Ids of messages. */
  sent: number[];
  left_out: { id: number; reason: "no_text" }[];
  request: {
    path: string;
    fields: RequestField[];
    not_sent: RequestField[];
    /** `null` if it cannot be rebuilt exactly. */
    body: unknown;
  } | null;
}

export interface Message {
  id: number;
  role: "user" | "assistant";
  text: string;
  state: "complete" | "answering" | "stopped" | "failed" | "interrupted";
  error: string | null;
  cut_short: boolean;
  /** `null` until the reply ends, and when no call was made. */
  run: Run | null;
}

export interface ModelState {
  model: string | null;
  is_test: boolean;
  problem: "not_configured" | "missing_key" | null;
}

export type AnswerEvent =
  | { type: "start"; message: Message; reply: Message }
  | { type: "delta"; text: string }
  | { type: "end"; reply: Message };

export const getModel = () => callModule<ModelState>(ID, "/model");

export const listConversations = () => callModule<Conversation[]>(ID, "/conversations");

export const createConversation = () =>
  callModule<Conversation>(ID, "/conversations", { method: "POST" });

export const getMessages = async (id: string) =>
  (await callModule<{ messages: Message[] }>(ID, `/conversations/${id}`)).messages;

export const renameConversation = (id: string, title: string) =>
  callModule<Conversation>(ID, `/conversations/${id}`, { method: "PATCH", json: { title } });

export const deleteConversation = (id: string) =>
  callModule<undefined>(ID, `/conversations/${id}`, { method: "DELETE" });

export const sendMessage = (id: string, text: string, signal: AbortSignal) =>
  streamModule<AnswerEvent>(ID, `/conversations/${id}/messages`, {
    method: "POST",
    json: { text },
    signal,
  });

export const stopAnswer = (id: string) =>
  callModule<undefined>(ID, `/conversations/${id}/stop`, { method: "POST" });

export const getSent = (id: string, reply: number) =>
  callModule<Sent>(ID, `/conversations/${id}/replies/${String(reply)}/sent`);
