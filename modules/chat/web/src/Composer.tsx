import { Alert, Button, TextArea } from "@jimi/ui";
import { useModuleText } from "@jimi/web-sdk";
import { SendHorizontal, Square } from "lucide-react";
import { useRef, useState, type KeyboardEvent } from "react";

import { ID, type ModelState } from "./api";
import type { SendProblem } from "./useChat";

/** Enter that ends a word in an input method, for example for Chinese, is not meant to send. */
function isComposing(event: KeyboardEvent): boolean {
  // Safari ends the composition just before this event and leaves only the old key code.
  // eslint-disable-next-line @typescript-eslint/no-deprecated
  return event.nativeEvent.isComposing || event.keyCode === 229;
}

interface ComposerProps {
  model: ModelState | null;
  /** `null` sends the whole conversation. */
  historyLimit: number | null;
  /** A reply is being written, here or in another window. */
  answering: boolean;
  onSend: (text: string) => Promise<SendProblem | null>;
  onStop: () => void;
}

export function Composer({ model, historyLimit, answering, onSend, onStop }: ComposerProps) {
  const text = useModuleText(ID);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState<SendProblem | null>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const usable = model !== null && model.problem === null;
  const canSend = usable && !answering && !sending && draft.trim() !== "";

  async function send() {
    if (!canSend) return;
    const sent = draft;
    setDraft("");
    setProblem(null);
    setSending(true);
    const failure = await onSend(sent);
    setSending(false);
    setProblem(failure);
    // Give the text back, in front of anything written since.
    if (failure) setDraft((later) => (later ? `${sent}\n${later}` : sent));
  }

  return (
    <form
      className="mx-auto grid w-full max-w-3xl gap-2 px-section pb-section"
      onSubmit={(event) => {
        event.preventDefault();
        void send();
        field.current?.focus();
      }}
    >
      {model?.problem && (
        <Alert>{text(`problem.${model.problem}`, { model: model.model ?? "" })}</Alert>
      )}
      {problem && <Alert>{text(problem)}</Alert>}
      <div className="flex items-end gap-2">
        <TextArea
          ref={field}
          dir="auto"
          rows={2}
          aria-label={text("write")}
          placeholder={text("write")}
          value={draft}
          onChange={(event) => {
            setDraft(event.target.value);
          }}
          onKeyDown={(event) => {
            if (event.key !== "Enter" || event.shiftKey || isComposing(event)) return;
            event.preventDefault();
            void send();
          }}
        />
        {answering ? (
          <Button
            key="stop"
            variant="outline"
            onClick={() => {
              onStop();
              field.current?.focus();
            }}
          >
            <Square aria-hidden className="size-4" />
            {text("stop")}
          </Button>
        ) : (
          <Button key="send" type="submit" disabled={!canSend}>
            <SendHorizontal aria-hidden className="size-4 rtl:-scale-x-100" />
            {text("send")}
          </Button>
        )}
      </div>
      <p className="text-caption text-muted-foreground">
        {text("keys")}{" "}
        {usable &&
          text(
            model.is_test ? "sentToTest" : historyLimit === null ? "sentTo" : "sentToLimited",
            { model: model.model ?? "", limit: historyLimit ?? 0 },
          )}
      </p>
    </form>
  );
}
