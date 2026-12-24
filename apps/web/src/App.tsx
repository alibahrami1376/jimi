import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { fetchHealth, type Health } from "./health/fetchHealth";

type Value = "checking" | "up" | "down" | "unknown";

const VALUES: Record<Health | "loading", { api: Value; database: Value }> = {
  loading: { api: "checking", database: "checking" },
  healthy: { api: "up", database: "up" },
  databaseDown: { api: "up", database: "down" },
  apiDown: { api: "down", database: "unknown" },
};

const DOT: Record<Value, string> = {
  checking: "bg-slate-400 motion-safe:animate-pulse",
  up: "bg-emerald-600",
  down: "bg-red-600",
  unknown: "bg-slate-400",
};

function StatusRow({ label, value }: { label: string; value: Value }) {
  const { t } = useTranslation();
  return (
    <div className="flex items-center justify-between border-b border-slate-200 py-3">
      <dt>{label}</dt>
      <dd className="flex items-center gap-2 text-end">
        <span aria-hidden className={`size-2.5 rounded-full ${DOT[value]}`} />
        {t(`status.value.${value}`)}
      </dd>
    </div>
  );
}

export function App() {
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
    <main className="min-h-dvh bg-slate-50 px-6 py-16 text-slate-900">
      <div className="mx-auto max-w-md">
        <h1 className="text-3xl font-semibold">{t("app.title")}</h1>
        <h2 className="mt-8 text-lg font-medium">{t("status.heading")}</h2>
        <p role="status" className="mt-2 text-slate-700">
          {t(`status.summary.${health}`)}
        </p>
        <dl className="mt-4">
          <StatusRow label={t("status.api")} value={api} />
          <StatusRow label={t("status.database")} value={database} />
        </dl>
        <button
          type="button"
          onClick={retry}
          disabled={health === "loading"}
          className="mt-6 rounded-md bg-slate-900 px-4 py-2 text-white hover:bg-slate-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900 disabled:opacity-60"
        >
          {t("status.retry")}
        </button>
      </div>
    </main>
  );
}
