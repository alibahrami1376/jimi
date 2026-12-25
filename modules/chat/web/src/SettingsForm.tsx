import { Alert, Button, TextArea, TextField } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { useEffect, useId, useState } from "react";

import {
  getPreview,
  ID,
  type ChatSettings,
  type Message,
  type ModelState,
  type NextRequest,
  type OptionName,
  type OptionRule,
} from "./api";
import { FieldList, LeftOutList, Section } from "./parts";

const PREVIEW_MS = 400;

type NumberField = "temperature" | "top_p" | "max_tokens" | "history_limit";
type Draft = Record<NumberField | "system_prompt" | "stop", string>;
type Errors = Partial<Record<NumberField | "stop", string>>;

const EMPTY: Draft = {
  system_prompt: "",
  temperature: "",
  top_p: "",
  max_tokens: "",
  stop: "",
  history_limit: "",
};

function toDraft({ system_prompt, options, history_limit }: ChatSettings): Draft {
  const number = (value: number | null) => (value === null ? "" : String(value));
  return {
    system_prompt: system_prompt ?? "",
    temperature: number(options.temperature),
    top_p: number(options.top_p),
    max_tokens: number(options.max_tokens),
    // One in each line, so a line break inside one is written as \n.
    stop: options.stop.map((one) => one.replaceAll("\n", "\\n")).join("\n"),
    history_limit: number(history_limit),
  };
}

/** Also reads the digits and the decimal separator of a Persian keyboard. */
function toNumber(value: string): number | null {
  const plain = value
    .trim()
    .replace(/[۰-۹]/g, (digit) => String(digit.charCodeAt(0) - 0x06f0))
    .replace("٫", ".");
  return plain === "" ? null : Number(plain);
}

function read(
  draft: Draft,
  rule: (option: OptionName) => OptionRule | undefined,
  text: ReturnType<typeof useModuleText>,
): { settings: ChatSettings; errors: Errors } {
  const errors: Errors = {};
  const decimal = (name: "temperature" | "top_p") => {
    const value = toNumber(draft[name]);
    const maximum = rule(name)?.maximum ?? (name === "top_p" ? 1 : null);
    if (value !== null && !(value >= 0 && value <= (maximum ?? Number.MAX_VALUE))) {
      errors[name] =
        maximum === null
          ? text("settings.notNegative")
          : text("settings.between", { minimum: 0, maximum });
    }
    return value;
  };
  const whole = (name: "max_tokens" | "history_limit") => {
    const value = toNumber(draft[name]);
    if (value !== null && !(Number.isInteger(value) && value >= 1 && value <= 1_000_000)) {
      errors[name] = text("settings.whole");
    }
    return value;
  };
  const stop = draft.stop
    .split("\n")
    .filter((line) => line.trim() !== "")
    .map((line) => line.replaceAll("\\n", "\n"));
  const most = rule("stop")?.max_items ?? null;
  if (most !== null && stop.length > most) errors.stop = text("settings.atMost", { most });
  return {
    settings: {
      system_prompt: draft.system_prompt.trim() ? draft.system_prompt : null,
      options: {
        temperature: decimal("temperature"),
        top_p: decimal("top_p"),
        max_tokens: whole("max_tokens"),
        stop,
      },
      history_limit: whole("history_limit"),
    },
    errors,
  };
}

/** What the next message would send with these settings. Asks again a moment after a change. */
function usePreview(conversation: string | null, settings: ChatSettings | null, version: string) {
  const [result, setResult] = useState<{ key: string; next: NextRequest | null } | null>(null);
  const body = settings && JSON.stringify(settings);
  const key = `${version} ${body ?? ""}`;
  useEffect(() => {
    if (body === null) return;
    let current = true;
    const show = (next: NextRequest | null) => {
      if (current) setResult({ key, next });
    };
    const timer = setTimeout(() => {
      getPreview(conversation, JSON.parse(body) as ChatSettings).then(show, () => {
        show(null);
      });
    }, PREVIEW_MS);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [conversation, body, key]);
  return { loading: body !== null && result?.key !== key, next: result?.next ?? null };
}

interface SettingsFormProps {
  conversation: string | null;
  messages: Message[];
  model: ModelState | null;
  saved: ChatSettings;
  shown: boolean;
  onSave: (settings: ChatSettings) => Promise<void>;
  onSaveDefaults: (settings: ChatSettings) => Promise<void>;
}

export function SettingsForm({
  conversation,
  messages,
  model,
  saved,
  shown,
  onSave,
  onSaveDefaults,
}: SettingsFormProps) {
  const text = useModuleText(ID);
  const id = useId();
  const [draft, setDraft] = useState(() => toDraft(saved));
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState<"saved" | "savedDefaults" | "failed" | null>(null);

  const rule = (option: OptionName) => model?.options?.find((one) => one.option === option);
  const { settings, errors } = read(draft, rule, text);
  const valid = Object.keys(errors).length === 0;
  const changed = !valid || JSON.stringify(settings) !== JSON.stringify(saved);

  const last = messages.at(-1);
  const { loading, next } = usePreview(
    conversation,
    shown && valid ? settings : null,
    [model?.model, model?.is_test, last?.id, last?.state].join(" "),
  );

  function change(values: Partial<Draft>) {
    setDraft((old) => ({ ...old, ...values }));
    setStatus(null);
  }

  async function save(action: (settings: ChatSettings) => Promise<void>, done: typeof status) {
    if (!valid || saving) return;
    setSaving(true);
    setStatus(null);
    try {
      await action(settings);
      setStatus(done);
    } catch {
      setStatus("failed");
    }
    setSaving(false);
  }

  const hint = (name: NumberField) => {
    const note = name === "history_limit" ? null : rule(name)?.note;
    return (
      <>
        {errors[name] && <span className="block text-destructive">{errors[name]}</span>}
        {text(name === "history_limit" ? "settings.historyHint" : `field.${name}`)}
        {note && ` ${text(`settings.note.${note}`)}`}
      </>
    );
  };
  const numberField = (name: NumberField) => (
    <TextField
      dir="ltr"
      inputMode={name === "max_tokens" || name === "history_limit" ? "numeric" : "decimal"}
      autoComplete="off"
      label={text(`option.${name}`)}
      placeholder={text(name === "history_limit" ? "settings.all" : "settings.notSent")}
      hint={hint(name)}
      aria-invalid={errors[name] !== undefined}
      value={draft[name]}
      onChange={(event) => {
        change({ [name]: event.target.value });
      }}
    />
  );

  return (
    <div className="grid gap-section">
      <form
        className="grid gap-section"
        onSubmit={(event) => {
          event.preventDefault();
          void save(onSave, "saved");
        }}
      >
        <p className="text-muted-foreground">{text("settings.about")}</p>
        <div className="grid gap-1">
          <label htmlFor={`${id}-system`} className="font-medium">
            {text("option.system")}
          </label>
          <TextArea
            id={`${id}-system`}
            dir="auto"
            rows={3}
            maxLength={100_000}
            placeholder={text("settings.notSent")}
            aria-describedby={`${id}-system-hint`}
            value={draft.system_prompt}
            onChange={(event) => {
              change({ system_prompt: event.target.value });
            }}
          />
          <p id={`${id}-system-hint`} className="text-caption text-muted-foreground">
            {text("field.system")}
          </p>
        </div>
        {numberField("history_limit")}
        {numberField("temperature")}
        {numberField("top_p")}
        {numberField("max_tokens")}
        <div className="grid gap-1">
          <label htmlFor={`${id}-stop`} className="font-medium">
            {text("option.stop")}
          </label>
          <TextArea
            id={`${id}-stop`}
            dir="auto"
            rows={2}
            placeholder={text("settings.notSent")}
            aria-describedby={`${id}-stop-hint`}
            aria-invalid={errors.stop !== undefined}
            value={draft.stop}
            onChange={(event) => {
              change({ stop: event.target.value });
            }}
          />
          <p id={`${id}-stop-hint`} className="text-caption text-muted-foreground">
            {errors.stop && <span className="block text-destructive">{errors.stop}</span>}
            {text("field.stop")} {text("settings.stopHint")}
          </p>
        </div>
        <div className="grid gap-2">
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={!valid || !changed || saving}>
              {text("save")}
            </Button>
            <Button
              variant="outline"
              disabled={JSON.stringify(draft) === JSON.stringify(EMPTY)}
              onClick={() => {
                change(EMPTY);
              }}
            >
              {text("settings.reset")}
            </Button>
            <Button
              variant="outline"
              disabled={!valid || saving}
              onClick={() => void save(onSaveDefaults, "savedDefaults")}
            >
              {text("settings.useForNew")}
            </Button>
          </div>
          <p role="status" className="text-caption text-muted-foreground">
            {status && status !== "failed" && `${text(`settings.${status}`)} `}
            {changed && text("settings.unsaved")}
          </p>
          {status === "failed" && <Alert>{text("changeFailed")}</Alert>}
        </div>
      </form>

      <Section title={text(changed ? "settings.nextUnsaved" : "settings.next")}>
        {!valid && <p className="text-muted-foreground">{text("settings.fixFirst")}</p>}
        {valid && !next && (
          <p className="text-muted-foreground">
            {text(loading ? "loading" : "settings.previewFailed")}
          </p>
        )}
        {valid && next && (
          <div className="grid gap-item" aria-busy={loading}>
            <p dir="auto" className="rtl:text-right">
              {text(next.sent.length === 0 ? "settings.onlyNew" : "settings.willSend", {
                count: next.sent.length + 1,
              })}{" "}
              {text(settings.system_prompt ? "settings.withSystem" : "settings.withoutSystem")}
            </p>
            <LeftOutList items={next.left_out} messages={messages} />
            {next.problem && (
              <Alert>
                {text(`error.${next.problem}`, {
                  options: next.refused_options.map((one) => text(`option.${one}`)).join(", "),
                })}
              </Alert>
            )}
            {next.request && <FieldList fields={next.request.fields} sent />}
            {!next.request && !next.problem && (
              <p className="text-muted-foreground">
                {text(model?.is_test ? "settings.test" : "error.not_configured")}
              </p>
            )}
          </div>
        )}
      </Section>
    </div>
  );
}
