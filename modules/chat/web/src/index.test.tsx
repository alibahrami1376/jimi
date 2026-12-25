import { OpenPageContext, OpenRequestContext } from "@jimi/web-sdk";
import { loadText } from "@jimi/web-sdk/testing";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, expect, test, vi } from "vitest";

import module from ".";
import type { ChatSettings, Message, ModelState, NextRequest, Run, Sent } from "./api";

const NO_SETTINGS: ChatSettings = {
  system_prompt: null,
  options: { temperature: null, top_p: null, max_tokens: null, stop: [] },
  history_limit: null,
};

/** A small stand-in for the chat's API. The test decides when each part of a reply arrives. */
class FakeApi {
  model: ModelState = { model: "normal", is_test: true, problem: null };
  threads = new Map<string, { title: string; messages: Message[] }>();
  calls: string[] = [];
  sendStatus = 200;
  defaults = NO_SETTINGS;
  settings = new Map<string, ChatSettings>();
  previews: unknown[] = [];
  next: NextRequest = {
    sent: [],
    left_out: [],
    request: null,
    problem: null,
    refused_options: [],
  };
  sent: Sent = { recorded: true, system_prompt: null, sent: [], left_out: [], request: null };
  aborted = false;
  private stream: ReadableStreamDefaultController<Uint8Array> | null = null;

  fetch = (url: string, init: RequestInit = {}): Promise<Response> => {
    const path = url.replace("/api/modules/chat", "");
    const method = init.method ?? "GET";
    if (method !== "GET") this.calls.push(`${method} ${path}`);
    return Promise.resolve(this.answer(method, path, init));
  };

  private answer(method: string, path: string, init: RequestInit): Response {
    const [, , id = "", action] = path.split("/");
    const thread = this.threads.get(id);
    const body = JSON.parse((init.body as string | undefined) ?? "{}") as Record<string, string>;
    const row = (key: string) => ({ id: key, title: this.threads.get(key)?.title });
    if (path === "/default-settings") {
      if (method === "PUT") this.defaults = JSON.parse(init.body as string) as ChatSettings;
      return Response.json(this.defaults);
    }
    if (path === "/preview") {
      this.previews.push(JSON.parse(init.body as string));
      return Response.json(this.next);
    }
    if (path === "/model") return Response.json(this.model);
    if (path === "/conversations" && method === "GET") {
      return Response.json([...this.threads.keys()].map(row));
    }
    if (path === "/conversations") {
      const created = `c${String(this.threads.size + 1)}`;
      this.threads.set(created, { title: "", messages: [] });
      this.settings.set(created, this.defaults);
      return Response.json({ ...row(created), messages: [], settings: this.defaults });
    }
    if (!thread) return new Response("", { status: 404 });
    if (action === "settings") {
      this.settings.set(id, JSON.parse(init.body as string) as ChatSettings);
      return Response.json(this.settings.get(id));
    }
    if (action === "replies") return Response.json(this.sent);
    if (action === "stop") return new Response(null, { status: 204 });
    if (action === "messages") return this.send(thread, body.text ?? "", init);
    if (method === "DELETE") {
      this.threads.delete(id);
      return new Response(null, { status: 204 });
    }
    if (method === "PATCH") thread.title = body.title ?? "";
    const settings = this.settings.get(id) ?? NO_SETTINGS;
    return Response.json({ ...row(id), messages: thread.messages, settings });
  }

  private send(
    thread: { title: string; messages: Message[] },
    text: string,
    init: RequestInit,
  ): Response {
    if (this.sendStatus !== 200) return new Response("", { status: this.sendStatus });
    thread.title ||= text;
    const count = thread.messages.length;
    const user = message({ id: count + 1, role: "user", text });
    const reply = message({ id: count + 2, state: "answering", text: "" });
    thread.messages.push(user, reply);
    init.signal?.addEventListener("abort", () => {
      this.aborted = true;
    });
    const stream = new ReadableStream<Uint8Array>({
      start: (controller) => {
        this.stream = controller;
      },
    });
    this.push({ type: "start", message: user, reply });
    return new Response(stream);
  }

  push(event: unknown, cutInTwo = false) {
    const bytes = new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`);
    const cut = cutInTwo ? Math.floor(bytes.length / 2) : bytes.length;
    this.stream?.enqueue(bytes.slice(0, cut));
    if (cutInTwo) this.stream?.enqueue(bytes.slice(cut));
  }

  close() {
    this.stream?.close();
  }
}

const message = (values: Partial<Message>): Message => ({
  id: 1,
  role: "assistant",
  text: "",
  state: "complete",
  error: null,
  cut_short: false,
  run: null,
  ...values,
});

let api: FakeApi;

beforeAll(() => loadText(module));

beforeEach(() => {
  api = new FakeApi();
  vi.stubGlobal("fetch", api.fetch);
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(private readonly onChange: (entries: { isIntersecting: boolean }[]) => void) {}
      observe() {
        this.onChange([{ isIntersecting: true }]);
      }
      disconnect() {
        // nothing to release
      }
    },
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const Page = module.page;
const field = () => screen.getByLabelText<HTMLTextAreaElement>("Write a message");

async function write(text: string) {
  render(<Page />);
  await screen.findByText(/Answers come from the test model/);
  fireEvent.change(field(), { target: { value: text } });
}

async function send(text: string) {
  await write(text);
  fireEvent.keyDown(field(), { key: "Enter" });
  await screen.findByRole("button", { name: "Stop" });
}

test("a reply arrives in parts and the conversation appears in the list", async () => {
  await send("سلام");
  expect(field().value).toBe("");
  const log = screen.getByRole("log");
  expect(log.textContent).toContain("سلام");
  expect(log.getAttribute("aria-busy")).toBe("true");
  await screen.findByRole("button", { name: "سلام" });

  act(() => {
    api.push({ type: "delta", text: "درود " }, true);
  });
  await screen.findByText("درود");
  act(() => {
    api.push({ type: "delta", text: "**بر تو**" });
    api.push({ type: "end", reply: message({ id: 2, text: "درود **بر تو**" }) });
    api.close();
  });
  await screen.findByRole("button", { name: "Send" });
  expect(screen.queryByText(/tokens/)).toBeNull();
  expect(screen.getByText("بر تو").tagName).toBe("STRONG");
  expect(log.getAttribute("aria-busy")).toBe("false");
});

test("Shift+Enter, and Enter while composing, do not send", async () => {
  await write("にほん");
  fireEvent.keyDown(field(), { key: "Enter", shiftKey: true });
  fireEvent.keyDown(field(), { key: "Enter", isComposing: true });
  fireEvent.keyDown(field(), { key: "Enter", keyCode: 229 });
  expect(api.calls).toEqual([]);
  expect(field().value).toBe("にほん");
});

test("Stop asks the server, and the text so far stays", async () => {
  const run: Run = {
    connection: "openai_compatible",
    model: "some-model",
    address: "http://127.0.0.1:11434/v1",
    status: "cancelled",
    error: null,
    started_at: "2026-12-25T05:00:00Z",
    duration_ms: 2345,
    first_chunk_ms: 400,
    input_tokens: 1234,
    output_tokens: null,
    finish_reason: null,
  };
  await send("hello");
  act(() => {
    api.push({ type: "delta", text: "half" });
  });
  await screen.findByText("half");
  fireEvent.click(screen.getByRole("button", { name: "Stop" }));
  expect(api.calls.at(-1)).toBe("POST /conversations/c1/stop");
  act(() => {
    api.push({ type: "end", reply: message({ id: 2, text: "half", state: "stopped", run }) });
  });
  await screen.findByText("Stopped.");
  const details = screen.getByRole("group");
  expect(details.hasAttribute("open")).toBe(false);
  expect(within(details).getAllByText("2.3 s")).toHaveLength(2);
  const value = (name: string) => within(details).getByText(name).nextSibling?.textContent;
  expect(value("Address")).toBe("http://127.0.0.1:11434/v1");
  expect(value("Status")).toBe("Stopped");
  expect(value("Time to first text")).toBe("0.4 s");
  expect(value("Output tokens")).toBe("Unknown");
  expect(value("Finish reason")).toBe("Unknown");
  expect(within(details).queryByText("Error")).toBeNull();
  expect(screen.getByText("Input tokens: 1,234")).toBeTruthy();
  expect(screen.getByText("Output tokens: unknown")).toBeTruthy();
  expect(screen.getByText("half")).toBeTruthy();
});

test("a failed reply says why, and a lost server is noticed", async () => {
  await send("hello");
  act(() => {
    const reply = message({ id: 2, text: "part", state: "failed", error: "wrong_key" });
    api.push({ type: "end", reply });
  });
  expect((await screen.findByRole("alert")).textContent).toContain("refused the key");
  expect(screen.getByText("part")).toBeTruthy();

  fireEvent.change(field(), { target: { value: "again" } });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByRole("button", { name: "Stop" });
  act(() => {
    api.close();
  });
  await screen.findByText(/Jimi stopped before/);
});

test("a message that was not sent is given back", async () => {
  api.sendStatus = 503;
  await write("precious");
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByRole("alert");
  expect(field().value).toBe("precious");
});

test("without a key nothing can be sent, and the page says what to do", async () => {
  api.model = { model: "gpt", is_test: false, problem: "missing_key" };
  render(<Page />);
  expect((await screen.findByRole("alert")).textContent).toContain("The key for gpt is not set");
  fireEvent.change(field(), { target: { value: "hello" } });
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Send" }).disabled).toBe(true);
  fireEvent.keyDown(field(), { key: "Enter" });
  expect(api.calls).toEqual([]);
});

test("a real model is named, together with what it receives", async () => {
  api.model = { model: "gpt", is_test: false, problem: null };
  render(<Page />);
  await screen.findByText(/sends this whole conversation to gpt/);
  expect(screen.queryByText("Test model")).toBeNull();
});

test("a conversation is opened, renamed, and deleted only after a second question", async () => {
  api.threads.set("a", { title: "First", messages: [message({ text: "old reply" })] });
  render(<Page />);
  fireEvent.click(await screen.findByRole("button", { name: "First" }));
  await screen.findByText("old reply");

  fireEvent.click(screen.getByRole("button", { name: "Rename" }));
  fireEvent.change(screen.getByLabelText("Name of the conversation"), {
    target: { value: "Second" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save" }));
  await screen.findByRole("heading", { name: "Second" });

  fireEvent.click(screen.getByRole("button", { name: "Delete" }));
  fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Cancel" }));
  expect(api.threads.size).toBe(1);

  fireEvent.click(screen.getByRole("button", { name: "Delete" }));
  fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Delete" }));
  await waitFor(() => {
    expect(screen.queryByText("old reply")).toBeNull();
  });
  expect(api.threads.size).toBe(0);
});

test("closing the page closes the connection, so the server can stop the reply", async () => {
  await send("hello");
  cleanup();
  expect(api.aborted).toBe(true);
});

test("the Home card lists recent conversations, and the page opens the one asked for", async () => {
  const HomeCard = module.homeCard;
  if (!HomeCard) throw new Error("no card");
  for (let n = 1; n <= 6; n++) {
    api.threads.set(`c${String(n)}`, {
      title: `Talk ${String(n)}`,
      messages: [message({ text: `answer ${String(n)}` })],
    });
  }
  const open = vi.fn();
  render(
    <OpenPageContext value={open}>
      <HomeCard />
    </OpenPageContext>,
  );
  fireEvent.click(await screen.findByRole("button", { name: "Talk 2" }));
  expect(open).toHaveBeenCalledWith("c2");
  expect(screen.getAllByRole("listitem")).toHaveLength(5);
  cleanup();

  const page = (target: string) => (
    <OpenRequestContext value={{ target }}>
      <Page />
    </OpenRequestContext>
  );
  const { rerender } = render(page("c2"));
  await screen.findByText("answer 2");
  rerender(page("c3"));
  await screen.findByText("answer 3");
});

test("the Home card says when there is nothing, or when it cannot be loaded", async () => {
  const HomeCard = module.homeCard;
  if (!HomeCard) throw new Error("no card");
  render(<HomeCard />);
  await screen.findByText("Your conversations will appear here.");
  cleanup();
  vi.stubGlobal("fetch", () => Promise.resolve(new Response("", { status: 503 })));
  render(<HomeCard />);
  await screen.findByRole("alert");
  vi.stubGlobal("fetch", api.fetch);
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  await screen.findByText("Your conversations will appear here.");
});

test("What is sent shows the messages, the fields and the JSON of a reply", async () => {
  const run = { connection: "openai_compatible", status: "completed" } as Run;
  api.threads.set("a", {
    title: "First",
    messages: [
      message({ id: 11, role: "user", text: "سلام" }),
      message({ id: 12, text: "half an answer", state: "stopped", run }),
      message({ id: 13, role: "user", text: "again" }),
      message({ id: 14, state: "failed", error: "network", run }),
      message({ id: 15, role: "user", text: "<b>last</b>" }),
      message({ id: 16, text: "fine", run }),
    ],
  });
  api.sent = {
    recorded: true,
    system_prompt: null,
    sent: [11, 12, 13, 15],
    left_out: [{ id: 14, reason: "no_text" }],
    request: {
      path: "/v1/chat/completions",
      fields: [
        { name: "stream", meaning: "stream", value: true },
        { name: "odd", meaning: null, value: 1 },
      ],
      not_sent: [{ name: "temperature", meaning: "temperature", value: null }],
      body: { stream: true, messages: [] },
    },
  };
  const copy = vi.fn(() => Promise.resolve());
  vi.stubGlobal("navigator", { clipboard: { writeText: copy } });
  render(<Page />);
  fireEvent.click(await screen.findByRole("button", { name: "First" }));
  await screen.findByText("fine");

  const opener = screen.getByRole("button", { name: "What is sent" });
  opener.focus();
  fireEvent.click(opener);
  const panel = within(await screen.findByRole("complementary", { name: "What is sent" }));
  await panel.findByText("4 messages were sent, from message 1 to message 5.");
  expect(panel.getByText("For the reply in message 6")).toBeTruthy();
  expect(panel.getByText("2. Model (unfinished)")).toBeTruthy();
  expect(panel.getByText("Message 4: it has no text")).toBeTruthy();
  expect(panel.getByText("Added by the provider's library. Jimi has no description of it.")).toBeTruthy();
  expect(panel.getByText("temperature").closest("section")?.textContent).toContain("Not sent");

  const details = panel.getByText("Show the JSON").closest("details");
  if (!details) throw new Error("no JSON");
  details.open = true;
  fireEvent(details, new Event("toggle"));
  fireEvent.click(await panel.findByRole("button", { name: "Copy" }));
  await panel.findByText("Copied.");
  expect(copy).toHaveBeenCalledWith(JSON.stringify(api.sent.request?.body, null, 2));

  api.sent = { ...api.sent, recorded: false, request: null };
  fireEvent.click(panel.getByRole("button", { name: "Previous reply" }));
  await panel.findByText("For the reply in message 4");
  await panel.findByText(/^Not recorded: this reply/);
  await panel.findByText(/^Not recorded. The reply is older/);

  fireEvent.keyDown(panel.getByRole("heading", { name: "What is sent" }), { key: "Escape" });
  expect(screen.queryByRole("complementary")).toBeNull();
  expect(document.activeElement).toBe(opener);
});

const setting = (name: string) => screen.getByLabelText<HTMLInputElement>(name);
const type = (name: string, value: string) => {
  fireEvent.change(setting(name), { target: { value } });
};

test("settings are checked, saved for a new conversation, and shown before sending", async () => {
  api.model = {
    model: "gpt",
    is_test: false,
    problem: null,
    options: [
      { option: "temperature", name: "temperature", maximum: 1, max_items: null, note: null },
      { option: "stop", name: "stop", maximum: null, max_items: 2, note: null },
    ],
  };
  api.next = {
    ...api.next,
    request: {
      path: "/v1/x",
      fields: [{ name: "temperature", meaning: "temperature", value: 0.5 }],
      not_sent: [],
      body: null,
    },
  };
  render(<Page />);
  await screen.findByText(/sends this whole conversation to gpt/);
  fireEvent.click(screen.getByRole("button", { name: "What is sent" }));
  await screen.findByText("Only the new message.", { exact: false });
  const save = () => screen.getByRole<HTMLButtonElement>("button", { name: "Save" });
  expect(save().disabled).toBe(true);

  type("Temperature", "1.5");
  expect(screen.getByText("Enter a number from 0 to 1.")).toBeTruthy();
  expect(save().disabled).toBe(true);
  type("Temperature", "۰٫۵");
  type("Number of messages to send", "0");
  expect(screen.getByText("Enter a whole number from 1 on.")).toBeTruthy();
  type("Number of messages to send", "4");
  type("Stop sequences", "a\nb\nc");
  expect(screen.getByText("This provider takes at most 2.")).toBeTruthy();
  type("Stop sequences", "END\n\\n\\n");
  type("System prompt", "کوتاه بگو");
  expect(screen.getByText("There are changes that are not saved yet.")).toBeTruthy();

  const expected: ChatSettings = {
    system_prompt: "کوتاه بگو",
    options: { temperature: 0.5, top_p: null, max_tokens: null, stop: ["END", "\n\n"] },
    history_limit: 4,
  };
  fireEvent.click(save());
  await screen.findByText("Saved. They apply from the next message.");
  expect(api.settings.get("c1")).toEqual(expected);
  await screen.findByText(/at most the last 4 messages of this conversation to gpt/);
  await waitFor(() => {
    expect(api.previews.at(-1)).toEqual({ conversation: "c1", settings: expected });
  });
  await screen.findByText("0.5");

  fireEvent.click(screen.getByRole("button", { name: "Use for new conversations" }));
  await screen.findByText("New conversations will start with these.");
  expect(api.defaults).toEqual(expected);

  fireEvent.click(screen.getByRole("button", { name: "Clear all" }));
  expect(setting("System prompt").value).toBe("");
  expect(api.settings.get("c1")).toEqual(expected); // until it is saved
  fireEvent.click(save());
  await waitFor(() => {
    expect(api.settings.get("c1")).toEqual(NO_SETTINGS);
  });

  // Another new conversation has the defaults, and nothing of what was typed here.
  type("Top P", "0.1");
  const [startNew] = screen.getAllByRole("button", { name: "New chat" });
  if (!startNew) throw new Error("no button");
  fireEvent.click(startNew);
  expect(setting("Temperature").value).toBe("0.5");
  expect(setting("Top P").value).toBe("");
});

test("a refused setting is named, and left out messages are grouped", async () => {
  const [one, two, three] = [11, 12, 13];
  api.threads.set("a", {
    title: "First",
    messages: [
      message({ id: one, role: "user", text: "question" }),
      message({ id: two, text: "answer" }),
      message({
        id: three,
        state: "failed",
        error: "option_not_accepted",
        refused_options: ["temperature", "stop"],
      }),
    ],
  });
  api.next = {
    ...api.next,
    left_out: [
      { id: one, reason: "limit" },
      { id: two, reason: "limit" },
      { id: three, reason: "no_text" },
    ],
    problem: "option_not_accepted",
    refused_options: ["top_p"],
  };
  render(<Page />);
  fireEvent.click(await screen.findByRole("button", { name: "First" }));
  await screen.findByText(/does not accept this setting: Temperature, Stop sequences\./);
  fireEvent.click(screen.getByRole("button", { name: "What is sent" }));
  fireEvent.click(await screen.findByRole("button", { name: "Settings" }));
  await screen.findByText(/^Messages 1 to 2: over the number/);
  await screen.findByText("Message 3: it has no text");
  await screen.findByText(/does not accept this setting: Top P\./);
});
