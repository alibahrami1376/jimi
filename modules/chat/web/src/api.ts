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
  left_out: LeftOut[];
  request: RequestDetails | null;
}

export interface LeftOut {
  id: number;
  reason: "no_text" | "limit" | "starts_with_reply";
}

export interface RequestDetails {
  path: string;
  fields: RequestField[];
  not_sent: RequestField[];
  /** `null` if it cannot be rebuilt exactly. */
  body: unknown;
}

export type OptionName = "temperature" | "top_p" | "max_tokens" | "stop";

/** Everything that is `null` or empty is not sent. */
export interface ChatSettings {
  system_prompt: string | null;
  options: {
    temperature: number | null;
    top_p: number | null;
    max_tokens: number | null;
    stop: string[];
  };
  /** How many messages go out, with the new one. */
  history_limit: number | null;
}

/** What the next message would send. */
export interface NextRequest {
  /** The earlier messages. The new one follows them. */
  sent: number[];
  left_out: LeftOut[];
  request: RequestDetails | null;
  problem: string | null;
  refused_options: OptionName[];
}

export interface Message {
  id: number;
  role: "user" | "assistant";
  text: string;
  state: "complete" | "answering" | "stopped" | "failed" | "interrupted";
  error: string | null;
  /** The settings that the error is about. */
  refused_options?: OptionName[] | null;
  cut_short: boolean;
  /** `null` until the reply ends, and when no call was made. */
  run: Run | null;
}

export interface ModelState {
  model: string | null;
  is_test: boolean;
  problem: "not_configured" | "missing_key" | null;
  /** The limits that the provider documents. */
  options?: OptionRule[];
}

export interface OptionRule {
  option: OptionName;
  /** The provider's own name for it. */
  name: string;
  maximum: number | null;
  max_items: number | null;
  note: "always_sent" | "ignored_by_some" | null;
}

export interface Thread {
  messages: Message[];
  settings: ChatSettings;
}

export type AnswerEvent =
  | { type: "start"; message: Message; reply: Message }
  | { type: "delta"; text: string }
  | { type: "end"; reply: Message };

export const getModel = () => callModule<ModelState>(ID, "/model");

export const listConversations = () => callModule<Conversation[]>(ID, "/conversations");

export const createConversation = () =>
  callModule<Conversation & Thread>(ID, "/conversations", { method: "POST" });

export const getThread = (id: string) => callModule<Thread>(ID, `/conversations/${id}`);

export const putSettings = (id: string, settings: ChatSettings) =>
  callModule<ChatSettings>(ID, `/conversations/${id}/settings`, { method: "PUT", json: settings });

export const getDefaultSettings = () => callModule<ChatSettings>(ID, "/default-settings");

export const putDefaultSettings = (settings: ChatSettings) =>
  callModule<ChatSettings>(ID, "/default-settings", { method: "PUT", json: settings });

export const getPreview = (conversation: string | null, settings: ChatSettings) =>
  callModule<NextRequest>(ID, "/preview", { method: "POST", json: { conversation, settings } });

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
