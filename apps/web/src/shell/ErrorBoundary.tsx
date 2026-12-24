import { Alert, Button } from "@jimi/ui";
import { Component, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

/** Keeps a crash in one part of the page from taking down the rest. */
export class ErrorBoundary extends Component<
  { message: string; children: ReactNode; wrap?: (alert: ReactNode) => ReactNode },
  { crashed: boolean }
> {
  override state = { crashed: false };

  static getDerivedStateFromError() {
    return { crashed: true };
  }

  override render() {
    if (!this.state.crashed) return this.props.children;
    const alert = (
      <Crash
        message={this.props.message}
        onRetry={() => {
          this.setState({ crashed: false });
        }}
      />
    );
    return this.props.wrap ? this.props.wrap(alert) : alert;
  }
}

function Crash({ message, onRetry }: { message: string; onRetry: () => void }) {
  const { t } = useTranslation();
  return (
    <Alert
      action={
        <Button variant="outline" size="sm" onClick={onRetry}>
          {t("crash.retry")}
        </Button>
      }
    >
      {message}
    </Alert>
  );
}
