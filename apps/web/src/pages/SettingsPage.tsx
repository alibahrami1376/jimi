import { Alert, Card, CardTitle, Page, RadioGroup, RadioItem } from "@jimi/ui";
import { useTranslation } from "react-i18next";

import type { Theme } from "../api";
import { useTheme } from "../theme";
import { ModelCard } from "./ModelCard";

const THEMES: Theme[] = ["system", "light", "dark"];

export function SettingsPage() {
  const { t } = useTranslation();
  const { theme, setTheme, saveFailed } = useTheme();

  return (
    <Page title={t("settings.title")}>
      <Card className="grid gap-item">
        <CardTitle id="theme-label">{t("settings.theme")}</CardTitle>
        <RadioGroup
          aria-labelledby="theme-label"
          value={theme}
          onValueChange={(value) => {
            const next = THEMES.find((known) => known === value);
            if (next) setTheme(next);
          }}
        >
          {THEMES.map((value) => (
            <RadioItem key={value} value={value}>
              {t(`settings.${value}`)}
            </RadioItem>
          ))}
        </RadioGroup>
        {saveFailed && <Alert>{t("settings.saveFailed")}</Alert>}
      </Card>
      <ModelCard />
    </Page>
  );
}
