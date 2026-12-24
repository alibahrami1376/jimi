import { useModuleText } from "@jimi/web-sdk";
import { createContext, memo, use, type ReactNode } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

import { ID } from "./api";

/**
 * Each block takes its direction from its first letter. A paragraph inside a list or a quote
 * follows the whole list or quote, so that bullets and lines stay on the same side.
 */
const InsideBlock = createContext(false);

function Block({ children }: { children: ReactNode }) {
  return <InsideBlock value={true}>{children}</InsideBlock>;
}

function Paragraph({ children }: { children?: ReactNode }) {
  return <p dir={use(InsideBlock) ? undefined : "auto"}>{children}</p>;
}

/** Only complete web and mail addresses. Anything else is shown as plain text. */
function safeAddress(address: unknown): string | null {
  return typeof address === "string" && /^(https?:\/\/|mailto:)/i.test(address) ? address : null;
}

function Link({ address, children }: { address: unknown; children: ReactNode }) {
  const href = safeAddress(address);
  if (href === null) return <span>{children}</span>;
  return (
    <a href={href} title={href} target="_blank" rel="noopener noreferrer" className="underline">
      {children}
    </a>
  );
}

/** Loading an image tells its server that you read the reply, so it stays a link. */
function ImageLink({ address, name }: { address: unknown; name: string | undefined }) {
  const text = useModuleText(ID);
  return <Link address={address}>{text("image", { name: name ?? "" })}</Link>;
}

const components: Components = {
  p: Paragraph,
  h1: ({ children }) => <Heading>{children}</Heading>,
  h2: ({ children }) => <Heading>{children}</Heading>,
  h3: ({ children }) => <Heading>{children}</Heading>,
  h4: ({ children }) => <Heading>{children}</Heading>,
  h5: ({ children }) => <Heading>{children}</Heading>,
  h6: ({ children }) => <Heading>{children}</Heading>,
  ul: ({ children }) => (
    <ul dir="auto" className="grid list-disc gap-1 ps-6">
      <Block>{children}</Block>
    </ul>
  ),
  ol: ({ children, start }) => (
    <ol dir="auto" start={start} className="grid list-decimal gap-1 ps-8">
      <Block>{children}</Block>
    </ol>
  ),
  blockquote: ({ children }) => (
    <blockquote dir="auto" className="grid gap-item border-s-4 ps-4 text-muted-foreground">
      <Block>{children}</Block>
    </blockquote>
  ),
  pre: ({ children }) => (
    <pre
      dir="ltr"
      tabIndex={0}
      className="overflow-x-auto rounded-md border bg-muted p-4 text-start font-mono text-caption [&_code]:bg-transparent [&_code]:p-0"
    >
      {children}
    </pre>
  ),
  code: ({ children }) => (
    <code dir="ltr" className="rounded-sm bg-muted px-1 py-0.5 font-mono text-[0.9em]">
      {children}
    </code>
  ),
  table: ({ children }) => (
    <div className="overflow-x-auto">
      <table dir="auto" className="border-collapse">
        {children}
      </table>
    </div>
  ),
  th: ({ children }) => <th className="border px-3 py-1 text-start font-semibold">{children}</th>,
  td: ({ children }) => <td className="border px-3 py-1 text-start">{children}</td>,
  hr: () => <hr />,
  a: ({ href, children }) => <Link address={href}>{children}</Link>,
  img: ({ src, alt }) => <ImageLink address={src} name={alt} />,
};

function Heading({ children }: { children: ReactNode }) {
  return (
    <p dir="auto" role="heading" aria-level={4} className="text-heading font-semibold">
      {children}
    </p>
  );
}

const plugins = [remarkGfm];

/** A model's reply. HTML in it is shown as text, because react-markdown never runs it. */
export const Markdown = memo(function Markdown({ text }: { text: string }) {
  return (
    <div className="grid gap-item wrap-anywhere *:min-w-0">
      <ReactMarkdown remarkPlugins={plugins} components={components}>
        {text}
      </ReactMarkdown>
    </div>
  );
});
