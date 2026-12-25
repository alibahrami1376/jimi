import { Alert, Button, Card, CardTitle, Spinner } from "@jimi/ui";
import { useWhenShown } from "@jimi/web-sdk";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { listRuns, type RecentRun } from "../api";
import { useModulesContext } from "../modules/context";

const RUNNING_MS = 3000;

const COLUMNS = ["module", "model", "status", "time", "input", "output", "started"] as const;

function RunsTable({ runs, labelledBy }: { runs: RecentRun[]; labelledBy: string }) {
  const { t } = useTranslation();
  const { state } = useModulesContext();
  const modules = state.status === "ready" ? state.modules : [];
  const unknown = t("runs.unknown");
  // The core's own calls are connection tests. A removed module has only its id left.
  const nameOf = (id: string) =>
    id === "core" ? t("runs.core") : (modules.find((module) => module.id === id)?.name ?? id);

  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-labelledby={labelledBy}>
      <table className="w-full text-caption" aria-labelledby={labelledBy}>
        <thead>
          <tr className="border-b text-muted-foreground">
            {COLUMNS.map((column) => (
              <th key={column} scope="col" className="py-2 pe-4 text-start font-medium">
                {t(`runs.column.${column}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => {
            const cells = [
              nameOf(run.module_id),
              run.model,
              t(`runs.status.${run.status}`),
              run.duration_ms === null
                ? unknown
                : t("runs.seconds", { seconds: (run.duration_ms / 1000).toFixed(1) }),
              run.input_tokens?.toLocaleString("en") ?? unknown,
              run.output_tokens?.toLocaleString("en") ?? unknown,
              new Date(run.started_at).toLocaleString("en", {
                dateStyle: "medium",
                timeStyle: "short",
              }),
            ];
            return (
              <tr key={run.id} className="border-b last:border-b-0">
                {cells.map((cell, i) => (
                  <td key={COLUMNS[i]} className="py-2 pe-4 align-top">
                    <bdi>{cell}</bdi>
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** The latest model calls of all modules. A run holds no message text. */
export function RecentRuns() {
  const { t } = useTranslation();
  const heading = useId();
  const card = useRef<HTMLDivElement>(null);
  const [runs, setRuns] = useState<RecentRun[] | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(() => {
    listRuns().then(
      (latest) => {
        setRuns(latest);
        setFailed(false);
      },
      () => {
        setFailed(true);
      },
    );
  }, []);
  useWhenShown(card, load);

  const running = !failed && runs?.some((run) => run.status === "running");
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(load, RUNNING_MS);
    return () => {
      clearInterval(timer);
    };
  }, [running, load]);

  return (
    <Card>
      <div ref={card} className="grid gap-item">
        <CardTitle id={heading}>{t("runs.heading")}</CardTitle>
        {failed && (
          <Alert
            action={
              <Button variant="outline" size="sm" onClick={load}>
                {t("runs.retry")}
              </Button>
            }
          >
            {t("runs.failed")}
          </Alert>
        )}
        {runs === null && !failed && <Spinner label={t("runs.loading")} />}
        {runs?.length === 0 && <p className="text-muted-foreground">{t("runs.empty")}</p>}
        {runs !== null && runs.length > 0 && <RunsTable runs={runs} labelledBy={heading} />}
      </div>
    </Card>
  );
}
