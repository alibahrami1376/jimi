import { Card, CardTitle, Page } from "@jimi/ui";
import { useTranslation } from "react-i18next";

import { useModulesContext } from "../modules/context";
import { ErrorBoundary } from "../shell/ErrorBoundary";
import { SystemStatus } from "./SystemStatus";

export function HomePage() {
  const { t } = useTranslation();
  const { state } = useModulesContext();
  const pages = state.status === "ready" ? state.pages : [];

  return (
    <Page title={t("home.title")}>
      {pages.map(({ info, web }) => {
        const HomeCard = web?.homeCard;
        return (
          HomeCard && (
            <Card key={info.id}>
              <CardTitle className="mb-2">{info.name}</CardTitle>
              <ErrorBoundary message={t("crash.card", { name: info.name })}>
                <HomeCard />
              </ErrorBoundary>
            </Card>
          )
        );
      })}
      <SystemStatus />
    </Page>
  );
}
