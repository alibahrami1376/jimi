import { DirectionProvider, Spinner } from "@jimi/ui";
import { useTranslation } from "react-i18next";

import { ModulesContext } from "./modules/context";
import { useModules } from "./modules/useModules";
import { Shell } from "./shell/Shell";
import { ThemeProvider } from "./theme";

export function App() {
  const { t, i18n } = useTranslation();
  const modules = useModules();

  return (
    <ThemeProvider>
      <DirectionProvider dir={i18n.dir()}>
        <ModulesContext value={modules}>
          {modules.state.status === "loading" ? (
            <div className="p-page">
              <Spinner label={t("modules.loading")} />
            </div>
          ) : (
            <Shell modules={modules} />
          )}
        </ModulesContext>
      </DirectionProvider>
    </ThemeProvider>
  );
}
