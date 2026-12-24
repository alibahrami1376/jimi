import { Alert, Button, cn, Spinner } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { Plus } from "lucide-react";

import { ID, type Conversation } from "./api";

interface ConversationListProps {
  conversations: Conversation[] | null;
  failed: boolean;
  selected: string | null;
  onOpen: (id: string | null) => void;
  onRetry: () => void;
}

export function ConversationList({
  conversations,
  failed,
  selected,
  onOpen,
  onRetry,
}: ConversationListProps) {
  const text = useModuleText(ID);
  return (
    <nav
      aria-label={text("list")}
      className="flex shrink-0 flex-col gap-item border-b p-3 max-md:max-h-48 md:w-60 md:border-e md:border-b-0"
    >
      <Button
        variant="outline"
        onClick={() => {
          onOpen(null);
        }}
      >
        <Plus aria-hidden className="size-4" />
        {text("new")}
      </Button>
      {failed && (
        <Alert
          action={
            <Button variant="outline" size="sm" onClick={onRetry}>
              {text("retry")}
            </Button>
          }
        >
          {text("listFailed")}
        </Alert>
      )}
      {conversations === null && !failed && <Spinner label={text("loading")} />}
      {conversations?.length === 0 && (
        <p className="px-3 text-caption text-muted-foreground">{text("noConversations")}</p>
      )}
      <ul className="-m-1 grid min-h-0 gap-1 overflow-y-auto p-1">
        {conversations?.map(({ id, title }) => (
          <li key={id} className="min-w-0">
            <button
              type="button"
              dir="auto"
              aria-current={id === selected ? "true" : undefined}
              className={cn(
                "block w-full truncate rounded-md px-3 py-1.5 text-start hover:bg-muted",
                id === selected && "bg-accent text-accent-foreground hover:bg-accent",
              )}
              onClick={() => {
                onOpen(id);
              }}
            >
              {title || text("untitled")}
            </button>
          </li>
        ))}
      </ul>
    </nav>
  );
}
