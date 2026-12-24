import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { Connection, ConnectionOption, ModelSettings } from "../api";
import { i18n } from "../i18n";
import { ModelCard } from "./ModelCard";

const option = (
  type: ConnectionOption["type"],
  key: string | null,
  set: boolean,
  required = true,
): ConnectionOption => ({ type, key_variable: key, key_required: required, key_set: set });

const OPTIONS = [
  option("openai", "OPENAI_API_KEY", false),
  option("openai_compatible", "OPENAI_COMPATIBLE_API_KEY", false, false),
  option("anthropic", "ANTHROPIC_API_KEY", true),
];

let connection: Connection | null;
let environment: ModelSettings["environment"];
let options: ConnectionOption[];
let environmentError: ModelSettings["environment_error"];
let sent: [string, unknown][];
let testAnswer: () => Response;

beforeEach(() => {
  connection = null;
  environment = {};
  environmentError = null;
  options = OPTIONS;
  sent = [];
  testAnswer = () => Response.json({ error: null });
  // Radix measures radio buttons inside a form, which jsdom cannot do.
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe = () => undefined;
      unobserve = () => undefined;
    },
  );
  vi.stubGlobal("fetch", (url: string, init: RequestInit) => {
    if (init.method !== "GET") {
      const body = JSON.parse(init.body as string) as Connection;
      sent.push([`${init.method ?? ""} ${url}`, body]);
      if (url.endsWith("/test")) return Promise.resolve(testAnswer());
      connection = body;
    }
    return Promise.resolve(
      Response.json({
        connection: connection ?? { type: null, model: null, address: null },
        environment,
        environment_error: environmentError,
        options,
      }),
    );
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const type = (label: string, value: string) => {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
};
const button = (name: string) => screen.getByRole<HTMLButtonElement>("button", { name });

test("a missing key is named, together with what to do", async () => {
  render(<ModelCard />);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe(
    "OPENAI_API_KEY is not set. Add it to the .env file, then restart Jimi.",
  );
  fireEvent.click(screen.getByRole("radio", { name: "Anthropic" }));
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByText("ANTHROPIC_API_KEY is set.")).toBeTruthy();
});

test("the address is asked for only where it applies", async () => {
  render(<ModelCard />);
  await screen.findByRole("radio", { name: "OpenAI", checked: true });
  expect(screen.queryByLabelText("Address")).toBeNull();
  expect(button("Save").disabled).toBe(true);

  fireEvent.click(screen.getByRole("radio", { name: /OpenAI-compatible/ }));
  type("Model name", "local");
  expect(button("Save").disabled).toBe(true);
  type("Address", "http://127.0.0.1:11434/v1");
  fireEvent.click(button("Save"));
  await screen.findByText("Saved.");
  expect(sent).toEqual([
    [
      "PUT /api/model",
      { type: "openai_compatible", model: "local", address: "http://127.0.0.1:11434/v1" },
    ],
  ]);
});

test("the test says what it costs, and reports the result", async () => {
  connection = { type: "anthropic", model: "saved-model", address: null };
  render(<ModelCard />);
  await screen.findByDisplayValue("saved-model");
  expect(screen.getByText(/sends one short request to the provider, which costs/)).toBeTruthy();
  expect(sent).toEqual([]); // nothing is sent before the button is pressed

  type("Model name", "other-model");
  fireEvent.click(button("Test connection"));
  await screen.findByText("The model answered.");
  expect(sent).toEqual([
    ["POST /api/model/test", { type: "anthropic", model: "other-model", address: null }],
  ]);

  testAnswer = () => Response.json({ error: "unknown_model" });
  fireEvent.click(button("Test connection"));
  await screen.findByText(i18n.t("model.error.unknown_model"));
});

test("fields from .env are read-only and name their variable", async () => {
  connection = { type: "openai", model: "env-model", address: null };
  environment = { type: "JIMI_MODEL_PROVIDER", model: "JIMI_MODEL_NAME" };
  render(<ModelCard />);
  const name = await screen.findByLabelText<HTMLInputElement>("Model name");
  expect(name.value).toBe("env-model");
  expect(name.readOnly).toBe(true);
  expect(screen.getByRole<HTMLButtonElement>("radio", { name: "Anthropic" }).disabled).toBe(true);
  expect(screen.getByText(/Set by JIMI_MODEL_PROVIDER/)).toBeTruthy();
  expect(screen.getByText(/Set by JIMI_MODEL_NAME/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
  expect(button("Test connection").disabled).toBe(false);
});

test("a mistake in .env is explained instead of the form", async () => {
  environmentError = "address_not_used";
  render(<ModelCard />);
  expect((await screen.findByRole("alert")).textContent).toContain("JIMI_MODEL_BASE_URL");
  expect(screen.queryByLabelText("Model name")).toBeNull();
});

test("a custom address says that it does not use the OpenAI key", async () => {
  connection = { type: "openai_compatible", model: "m", address: "https://host/v1" };
  options = [option("openai", "OPENAI_API_KEY", true), ...OPTIONS.slice(1)];
  testAnswer = () => Response.json({ error: "openai_key_not_used" });
  render(<ModelCard />);
  expect((await screen.findByRole("alert")).textContent).toContain(
    "A custom address uses OPENAI_COMPATIBLE_API_KEY",
  );
  fireEvent.click(button("Test connection"));
  await screen.findByText(/refused the request without a key/);
});
