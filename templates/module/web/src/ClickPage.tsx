import { Alert, Button, Card, Page, Spinner } from "@jimi/ui";
import { callModule, useModuleText } from "@jimi/web-sdk";
import { useEffect, useState } from "react";

const ID = "MODULE_ID";

interface ClickCount {
  count: number;
}

function useClicks() {
  const [count, setCount] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    callModule<ClickCount>(ID, "/clicks").then(
      (result) => {
        setCount(result.count);
      },
      () => {
        setFailed(true);
      },
    );
  }, []);

  async function add() {
    try {
      setCount((await callModule<ClickCount>(ID, "/clicks", { method: "POST" })).count);
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }

  return { count, failed, add };
}

export function ClickPage() {
  const text = useModuleText(ID);
  const { count, failed, add } = useClicks();

  return (
    <Page title={text("title")}>
      <Card className="grid justify-items-start gap-item">
        {count !== null && <p role="status">{text("count", { count })}</p>}
        {count === null && !failed && <Spinner label={text("loading")} />}
        {failed && <Alert>{text("failed")}</Alert>}
        <Button onClick={() => void add()}>{text("add")}</Button>
      </Card>
    </Page>
  );
}

export function ClickCard() {
  const text = useModuleText(ID);
  const { count, failed } = useClicks();
  if (failed) return <p>{text("failed")}</p>;
  return <p>{count === null ? text("loading") : text("count", { count })}</p>;
}
