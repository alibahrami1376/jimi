import { Alert, Button, Spinner } from "@jimi/ui";
import { useModuleText, useOpenPage, useWhenShown } from "@jimi/web-sdk";
import { useRef, useState } from "react";

import { ID, listConversations, type Conversation } from "./api";

const SHOWN = 5;

/** The latest conversations, on the Home page. */
export function ChatCard() {
  const text = useModuleText(ID);
  const open = useOpenPage();
  const card = useRef<HTMLDivElement>(null);
  const [conversations, setConversations] = useState<Conversation[] | null>(null);
  const [failed, setFailed] = useState(false);

  function load() {
    listConversations().then(
      (all) => {
        setConversations(all.slice(0, SHOWN));
        setFailed(false);
      },
      () => {
        setFailed(true);
      },
    );
  }
  useWhenShown(card, load);

  return (
    <div ref={card} className="grid gap-item">
      {failed && (
        <Alert
          action={
            <Button variant="outline" size="sm" onClick={load}>
              {text("retry")}
            </Button>
          }
        >
          {text("listFailed")}
        </Alert>
      )}
      {conversations === null && !failed && <Spinner label={text("loading")} />}
      {conversations?.length === 0 && (
        <p className="text-muted-foreground">{text("noConversations")}</p>
      )}
      {conversations !== null && conversations.length > 0 && (
        <ul aria-label={text("recent")} className="-mx-3 grid gap-1">
          {conversations.map(({ id, title }) => (
            <li key={id} className="min-w-0">
              <button
                type="button"
                dir="auto"
                className="block w-full truncate rounded-md px-3 py-1.5 text-start hover:bg-muted"
                onClick={() => {
                  open(id);
                }}
              >
                {title || text("untitled")}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
