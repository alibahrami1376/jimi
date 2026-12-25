import { Alert, Badge, Button, ConfirmDialog, TextField } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { FileSearch, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";

import { ID, type Conversation, type ModelState } from "./api";

interface ThreadHeaderProps {
  conversation: Conversation | undefined;
  model: ModelState | null;
  onRename: (title: string) => Promise<void>;
  onDelete: () => Promise<void>;
  onShowSent: () => void;
}

/** Give it the conversation's id as `key`, so that nothing half-done moves to another one. */
export function ThreadHeader({
  conversation,
  model,
  onRename,
  onDelete,
  onShowSent,
}: ThreadHeaderProps) {
  const text = useModuleText(ID);
  const [newTitle, setNewTitle] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);
  const [failed, setFailed] = useState(false);
  const title = conversation?.title || text("untitled");

  async function attempt(change: () => Promise<void>) {
    setFailed(false);
    try {
      await change();
    } catch {
      setFailed(true);
    }
  }

  return (
    <header className="grid gap-2 border-b px-section py-3">
      <div className="flex flex-wrap items-center gap-2">
        <h1 dir="auto" className="min-w-0 flex-1 truncate text-heading font-semibold">
          {title}
        </h1>
        {model?.is_test && <Badge tone="destructive">{text("testModel")}</Badge>}
        {model?.model && !model.is_test && <Badge dir="ltr">{model.model}</Badge>}
        {conversation && (
          <>
            <Button
              variant="ghost"
              size="icon"
              title={text("sent.title")}
              aria-label={text("sent.title")}
              onClick={onShowSent}
            >
              <FileSearch aria-hidden className="size-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              title={text("rename")}
              aria-label={text("rename")}
              onClick={() => {
                setNewTitle(conversation.title);
              }}
            >
              <Pencil aria-hidden className="size-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              title={text("delete")}
              aria-label={text("delete")}
              onClick={() => {
                setAsking(true);
              }}
            >
              <Trash2 aria-hidden className="size-4" />
            </Button>
          </>
        )}
      </div>
      {newTitle !== null && (
        <form
          className="flex flex-wrap items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            void attempt(async () => {
              await onRename(newTitle);
              setNewTitle(null);
            });
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape") setNewTitle(null);
          }}
        >
          <TextField
            autoFocus
            dir="auto"
            className="min-w-48 flex-1"
            label={text("renameLabel")}
            maxLength={200}
            value={newTitle}
            onChange={(event) => {
              setNewTitle(event.target.value);
            }}
          />
          <Button type="submit" disabled={!newTitle.trim()}>
            {text("save")}
          </Button>
          <Button
            variant="outline"
            onClick={() => {
              setNewTitle(null);
            }}
          >
            {text("cancel")}
          </Button>
        </form>
      )}
      {failed && <Alert>{text("changeFailed")}</Alert>}
      <ConfirmDialog
        open={asking}
        onOpenChange={setAsking}
        title={text("deleteTitle")}
        confirm={text("delete")}
        cancel={text("cancel")}
        onConfirm={() => void attempt(onDelete)}
      >
        {text("deleteText", { title })}
      </ConfirmDialog>
    </header>
  );
}
