// Development only. Sample text is written here, not in the language file: users never see it.
import {
  Alert,
  Badge,
  Button,
  Card,
  CardTitle,
  ConfirmDialog,
  DirectionProvider,
  EmptyState,
  Page,
  RadioGroup,
  RadioItem,
  Spinner,
  StatusDot,
  Switch,
  TextArea,
  TextField,
} from "@jimi/ui";
import { useState } from "react";
import { createRoot } from "react-dom/client";

import "./index.css";

const SAMPLES = {
  ltr: { title: "Components", text: "The quick brown fox, 1234", action: "Save", other: "Cancel" },
  rtl: { title: "اجزای رابط", text: "نمونهٔ متن فارسی با عدد ۱۲۳۴", action: "ذخیره", other: "انصراف" },
};

const COLORS = [
  "bg-background",
  "bg-card",
  "bg-muted",
  "bg-accent",
  "bg-primary",
  "bg-destructive",
  "bg-success",
  "bg-warning",
  "bg-border",
  "bg-input",
];

function Samples({ theme, dir }: { theme: "light" | "dark"; dir: "ltr" | "rtl" }) {
  const { title, text, action, other } = SAMPLES[dir];
  const [asking, setAsking] = useState(false);
  return (
    <DirectionProvider dir={dir}>
      <div dir={dir} className={`${theme} bg-background text-foreground`}>
        <Page title={`${title} (${theme}, ${dir})`}>
          <div className="flex flex-wrap gap-2">
            {COLORS.map((color) => (
              <span key={color} title={color} className={`size-8 rounded-md border ${color}`} />
            ))}
          </div>
          <Card className="grid gap-item">
            <CardTitle>{text}</CardTitle>
            <p>{text}</p>
            <p className="text-caption text-muted-foreground">{text}</p>
            <div className="flex flex-wrap items-center gap-2">
              <Button>{action}</Button>
              <Button variant="outline">{other}</Button>
              <Button variant="ghost" size="sm">
                {other}
              </Button>
              <Button disabled>{action}</Button>
              <Button
                variant="destructive"
                onClick={() => {
                  setAsking(true);
                }}
              >
                {action}
              </Button>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge>{action}</Badge>
              <Badge tone="success">{action}</Badge>
              <Badge tone="destructive">{action}</Badge>
              <StatusDot tone="neutral" />
              <StatusDot tone="success" />
              <StatusDot tone="destructive" />
            </div>
            <div className="flex gap-item">
              <Switch aria-label={action} />
              <Switch aria-label={action} defaultChecked />
              <Switch aria-label={action} disabled />
            </div>
            <RadioGroup aria-label={title} defaultValue="a">
              <RadioItem value="a">{action}</RadioItem>
              <RadioItem value="b">{other}</RadioItem>
            </RadioGroup>
            <TextField label={title} hint={text} defaultValue={action} />
            <TextArea aria-label={title} defaultValue={text} />
            <Spinner label={text} />
          </Card>
          <Alert
            action={
              <Button variant="outline" size="sm">
                {action}
              </Button>
            }
          >
            {text}
          </Alert>
          <EmptyState title={title}>{text}</EmptyState>
          <ConfirmDialog
            open={asking}
            onOpenChange={setAsking}
            title={title}
            confirm={action}
            cancel={other}
            onConfirm={() => undefined}
          >
            {text}
          </ConfirmDialog>
        </Page>
      </div>
    </DirectionProvider>
  );
}

const root = document.getElementById("root");
if (!root) throw new Error("Missing #root element");

createRoot(root).render(
  <div className="grid lg:grid-cols-2">
    <Samples theme="light" dir="ltr" />
    <Samples theme="dark" dir="ltr" />
    <Samples theme="light" dir="rtl" />
    <Samples theme="dark" dir="rtl" />
  </div>,
);
