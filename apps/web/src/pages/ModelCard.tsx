import {
  Alert,
  Button,
  Card,
  CardTitle,
  RadioGroup,
  RadioItem,
  Spinner,
  TextField,
} from "@jimi/ui";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import {
  getModel,
  putModel,
  testModel,
  type Connection,
  type ConnectionOption,
  type ConnectionType,
  type ModelErrorCode,
  type ModelSettings,
} from "../api";

type Status =
  | { kind: "idle" | "saving" | "saved" | "saveFailed" }
  | { kind: "testing" | "testPassed" | "testUnavailable" }
  | { kind: "testFailed"; error: ModelErrorCode };

function KeyLine({ option, openaiKeySet }: { option: ConnectionOption; openaiKeySet: boolean }) {
  const { t } = useTranslation();
  const { key_variable: variable, key_required: required, key_set: set } = option;
  if (variable === null) return null;
  if (set) return <p>{t("model.keySet", { variable })}</p>;
  if (option.type === "openai_compatible" && openaiKeySet) {
    return <Alert>{t("model.openaiKeyNotUsed")}</Alert>;
  }
  return required ? (
    <Alert>{t("model.keyMissing", { variable })}</Alert>
  ) : (
    <p className="text-muted-foreground">{t("model.keyOptional", { variable })}</p>
  );
}

function StatusLine({ status }: { status: Status }) {
  const { t } = useTranslation();
  switch (status.kind) {
    case "testing":
      return <Spinner label={t("model.testing")} />;
    case "saved":
    case "testPassed":
      return <p role="status">{t(`model.${status.kind}`)}</p>;
    case "saveFailed":
    case "testUnavailable":
      return <Alert>{t(`model.${status.kind}`)}</Alert>;
    case "testFailed":
      return <Alert>{t(`model.error.${status.error}`)}</Alert>;
    case "idle":
    case "saving":
      return null;
  }
}

function ModelForm({ connection, environment, options }: ModelSettings) {
  const { t } = useTranslation();
  const [saved, setSaved] = useState(connection);
  const [type, setType] = useState<ConnectionType>(
    options.find((option) => option.type === connection.type)?.type ?? "openai",
  );
  const [model, setModel] = useState(connection.model ?? "");
  const [address, setAddress] = useState(connection.address ?? "");
  const [status, setStatus] = useState<Status>({ kind: "idle" });

  const option = options.find((known) => known.type === type);
  const hasAddress = type === "openai_compatible";
  const fromEnv = (field: keyof Connection) => {
    const variable = environment[field];
    return variable === undefined ? undefined : t("model.fromEnv", { variable });
  };
  const nothingToSave =
    environment.type !== undefined &&
    environment.model !== undefined &&
    (!hasAddress || environment.address !== undefined);
  const busy = status.kind === "saving" || status.kind === "testing";
  const incomplete = !model.trim() || (hasAddress && !address.trim());
  const values: Connection = { type, model, address: hasAddress ? address : null };

  function change(update: () => void) {
    update();
    setStatus({ kind: "idle" }); // it was about the old values
  }

  async function save() {
    setStatus({ kind: "saving" });
    try {
      setSaved((await putModel(values)).connection);
      setStatus({ kind: "saved" });
    } catch {
      setStatus({ kind: "saveFailed" });
    }
  }

  async function test() {
    setStatus({ kind: "testing" });
    try {
      const { error } = await testModel(values);
      setStatus(error === null ? { kind: "testPassed" } : { kind: "testFailed", error });
    } catch {
      setStatus({ kind: "testUnavailable" });
    }
  }

  return (
    <form
      className="grid gap-section"
      onSubmit={(event) => {
        event.preventDefault();
        if (!busy && !nothingToSave) void save();
      }}
    >
      <RadioGroup
        aria-label={t("model.typeLabel")}
        value={type}
        disabled={busy || environment.type !== undefined}
        onValueChange={(value) => {
          const next = options.find((known) => known.type === value);
          // A name from one provider means nothing to another.
          if (next)
            change(() => {
              setType(next.type);
              if (environment.model === undefined) {
                setModel(next.type === saved.type ? (saved.model ?? "") : "");
              }
            });
        }}
      >
        {options.map((known) => (
          <RadioItem key={known.type} value={known.type}>
            {t(`model.type.${known.type}`)}
          </RadioItem>
        ))}
      </RadioGroup>
      {environment.type !== undefined && (
        <p className="text-caption text-muted-foreground">{fromEnv("type")}</p>
      )}
      <TextField
        label={t("model.name")}
        hint={fromEnv("model") ?? t(`model.example.${type}`)}
        value={model}
        readOnly={busy || environment.model !== undefined}
        dir="ltr"
        spellCheck={false}
        autoComplete="off"
        onChange={(event) => {
          change(() => {
            setModel(event.target.value);
          });
        }}
      />
      {hasAddress && (
        <TextField
          label={t("model.address")}
          hint={fromEnv("address") ?? t("model.addressHint")}
          value={address}
          readOnly={busy || environment.address !== undefined}
          dir="ltr"
          spellCheck={false}
          autoComplete="off"
          onChange={(event) => {
            change(() => {
              setAddress(event.target.value);
            });
          }}
        />
      )}
      {option && (
        <KeyLine
          option={option}
          openaiKeySet={options.some((known) => known.type === "openai" && known.key_set)}
        />
      )}
      <div className="grid gap-item">
        <div className="flex flex-wrap gap-2">
          {!nothingToSave && (
            <Button type="submit" disabled={incomplete} aria-disabled={busy}>
              {t("model.save")}
            </Button>
          )}
          <Button
            variant="outline"
            disabled={incomplete}
            aria-disabled={busy}
            onClick={() => {
              if (!busy) void test();
            }}
          >
            {t("model.test")}
          </Button>
        </div>
        <p className="text-caption text-muted-foreground">
          {type === "test" ? t("model.testHintFree") : t("model.testHint")}
        </p>
        <StatusLine status={status} />
      </div>
    </form>
  );
}

export function ModelCard() {
  const { t } = useTranslation();
  const [settings, setSettings] = useState<ModelSettings | "failed" | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    getModel().then(setSettings, () => {
      setSettings("failed");
    });
  }, [attempt]);

  return (
    <Card className="grid gap-section">
      <div>
        <CardTitle>{t("model.heading")}</CardTitle>
        <p className="text-muted-foreground">{t("model.intro")}</p>
      </div>
      {settings === null && <Spinner label={t("model.loading")} />}
      {settings === "failed" && (
        <Alert
          action={
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setSettings(null);
                setAttempt(attempt + 1);
              }}
            >
              {t("model.retry")}
            </Button>
          }
        >
          {t("model.loadFailed")}
        </Alert>
      )}
      {settings !== null &&
        settings !== "failed" &&
        (settings.environment_error === null ? (
          <ModelForm {...settings} />
        ) : (
          <Alert>{t(`model.envError.${settings.environment_error}`)}</Alert>
        ))}
    </Card>
  );
}
