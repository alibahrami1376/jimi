import { Alert, Badge, Card, EmptyState, Page, Switch } from "@jimi/ui";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { ModuleInfo } from "../api";
import { useModulesContext } from "../modules/context";

const TONES = { enabled: "success", disabled: "neutral", failed: "destructive" } as const;

function ModuleRow({ module }: { module: ModuleInfo }) {
  const { t } = useTranslation();
  const { switchTo } = useModulesContext();
  const [busy, setBusy] = useState(false);
  const [switchFailed, setSwitchFailed] = useState(false);
  const { name, version, state, error } = module;

  async function change(enabled: boolean) {
    setBusy(true);
    setSwitchFailed(false);
    try {
      await switchTo(module.id, enabled);
    } catch {
      setSwitchFailed(true);
    }
    setBusy(false);
  }

  return (
    <li>
      <Card className="grid gap-item">
        <div className="flex items-center gap-4">
          <div className="min-w-0 flex-1">
            <h2 className="flex flex-wrap items-center gap-2 text-heading font-semibold">
              {name}
              <Badge tone={TONES[state]}>{t(`modules.state.${state}`)}</Badge>
            </h2>
            {version !== null && (
              <p className="text-caption text-muted-foreground">
                {t("modules.version", { version })}
              </p>
            )}
          </div>
          {state !== "failed" && (
            <Switch
              aria-label={t("modules.switch", { name })}
              checked={state === "enabled"}
              aria-disabled={busy}
              onCheckedChange={(enabled) => {
                if (!busy) void change(enabled);
              }}
            />
          )}
        </div>
        {error !== null && <p className="text-destructive">{t(`modules.error.${error}`)}</p>}
        {switchFailed && <Alert>{t("modules.switchFailed", { name })}</Alert>}
      </Card>
    </li>
  );
}

export function ModulesPage() {
  const { t } = useTranslation();
  const { state } = useModulesContext();

  return (
    <Page title={t("modules.title")}>
      {state.status === "ready" &&
        (state.modules.length > 0 ? (
          <ul className="grid gap-item">
            {state.modules.map((module) => (
              <ModuleRow key={module.id} module={module} />
            ))}
          </ul>
        ) : (
          <EmptyState title={t("modules.empty")}>{t("modules.emptyHint")}</EmptyState>
        ))}
    </Page>
  );
}
