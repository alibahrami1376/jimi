import { Card, CardTitle, Page } from "@jimi/ui";
import { OpenPageContext } from "@jimi/web-sdk";
import { use, useMemo, type ComponentType } from "react";
import { useTranslation } from "react-i18next";

import type { ModuleInfo } from "../api";
import { useModulesContext } from "../modules/context";
import { ErrorBoundary } from "../shell/ErrorBoundary";
import { modulePageId, OpenAnyPageContext } from "../shell/openPage";
import { RecentRuns } from "./RecentRuns";
import { SystemStatus } from "./SystemStatus";

function ModuleCard({ info, Content }: { info: ModuleInfo; Content: ComponentType }) {
  const { t } = useTranslation();
  const openAny = use(OpenAnyPageContext);
  const open = useMemo(
    () => (target?: string) => {
      openAny(modulePageId(info.id), target);
    },
    [openAny, info.id],
  );
  return (
    <Card>
      <CardTitle className="mb-2">{info.name}</CardTitle>
      <ErrorBoundary message={t("crash.card", { name: info.name })}>
        <OpenPageContext value={open}>
          <Content />
        </OpenPageContext>
      </ErrorBoundary>
    </Card>
  );
}

export function HomePage() {
  const { t } = useTranslation();
  const { state } = useModulesContext();
  const pages = state.status === "ready" ? state.pages : [];

  return (
    <Page title={t("home.title")}>
      {pages.map(
        ({ info, web }) =>
          web?.homeCard && <ModuleCard key={info.id} info={info} Content={web.homeCard} />,
      )}
      <RecentRuns />
      <SystemStatus />
    </Page>
  );
}
