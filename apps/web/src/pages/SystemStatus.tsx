import { Button, Card, CardTitle, StatusDot } from "@jimi/ui";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { fetchHealth, type Health } from "../health/fetchHealth";

type Value = "checking" | "up" | "down" | "unknown";

const VALUES: Record<Health | "loading", { api: Value; database: Value }> = {
  loading: { api: "checking", database: "checking" },
  healthy: { api: "up", database: "up" },
  databaseDown: { api: "up", database: "down" },
  apiDown: { api: "down", database: "unknown" },
};

const TONES = {
  checking: "neutral",
  up: "success",
  down: "destructive",
  unknown: "neutral",
} as const;

function StatusRow({ label, value }: { label: string; value: Value }) {
  const { t } = useTranslation();
  return (
    <div className="flex items-center justify-between border-b py-item last:border-b-0">
      <dt>{label}</dt>
      <dd className="flex items-center gap-2">
        <StatusDot tone={TONES[value]} />
        {t(`status.value.${value}`)}
      </dd>
    </div>
  );
}

export function SystemStatus() {
  const { t } = useTranslation();
  const [health, setHealth] = useState<Health | "loading">("loading");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    void fetchHealth().then((result) => {
      if (current) setHealth(result);
    });
    return () => {
      current = false;
    };
  }, [attempt]);

  function retry() {
    setHealth("loading");
    setAttempt((n) => n + 1);
  }

  const { api, database } = VALUES[health];

  return (
    <Card>
      <div className="flex items-center justify-between gap-item">
        <CardTitle>{t("status.heading")}</CardTitle>
        <Button variant="outline" size="sm" onClick={retry} disabled={health === "loading"}>
          {t("status.retry")}
        </Button>
      </div>
      <p role="status" className="mt-1 text-muted-foreground">
        {t(`status.summary.${health}`)}
      </p>
      <dl className="mt-2">
        <StatusRow label={t("status.api")} value={api} />
        <StatusRow label={t("status.database")} value={database} />
      </dl>
    </Card>
  );
}
