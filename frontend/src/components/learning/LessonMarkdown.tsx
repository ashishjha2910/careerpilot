import { Eye, EyeOff } from "lucide-react";
import { useState, type ReactNode } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button } from "@/components/ui/button";
import { isAnswerText, sectionId } from "@/lib/lessons";
import { isSafeUrl } from "@/lib/portfolio";

interface HastLike {
  type?: string;
  value?: string;
  children?: HastLike[];
}

function textOf(node: HastLike | undefined): string {
  if (!node) return "";
  if (node.type === "text") return node.value ?? "";
  return (node.children ?? []).map(textOf).join("");
}

function childrenText(children: ReactNode): string {
  if (typeof children === "string" || typeof children === "number") return String(children);
  if (Array.isArray(children)) return children.map(childrenText).join("");
  if (children && typeof children === "object" && "props" in children) {
    return childrenText((children as { props: { children?: ReactNode } }).props.children);
  }
  return "";
}

function AnswerReveal({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="my-3">
      <Button type="button" size="sm" variant="outline" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {open ? <EyeOff /> : <Eye />} {open ? "Hide answer" : "Show answer"}
      </Button>
      {open && <div className="mt-2 rounded-md border-l-4 border-success bg-success/5 px-4 py-2 text-sm [&>p]:my-1">{children}</div>}
    </div>
  );
}

const components: Components = {
  h1: ({ children }) => <h2 className="mt-8 mb-3 text-xl font-semibold">{children}</h2>,
  h2: ({ children }) => (
    <h2 id={sectionId(childrenText(children))} className="mt-10 mb-3 scroll-mt-20 border-b pb-2 text-lg font-semibold first:mt-0">{children}</h2>
  ),
  h3: ({ children }) => <h3 className="mt-6 mb-2 text-base font-semibold">{children}</h3>,
  p: ({ children }) => <p className="my-3 leading-7">{children}</p>,
  ul: ({ children }) => <ul className="my-3 list-disc space-y-1 pl-6">{children}</ul>,
  ol: ({ children }) => <ol className="my-3 list-decimal space-y-1 pl-6">{children}</ol>,
  li: ({ children }) => <li className="leading-7">{children}</li>,
  strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
  a: ({ href, children }) =>
    href && isSafeUrl(href) ? (
      <a href={href} target="_blank" rel="noopener noreferrer nofollow" className="text-primary underline underline-offset-4">{children}</a>
    ) : (
      <span>{children}</span>
    ),
  blockquote: ({ node, children }) =>
    isAnswerText(textOf(node as HastLike)) ? (
      <AnswerReveal>{children}</AnswerReveal>
    ) : (
      <blockquote className="my-4 border-l-4 pl-4 text-muted-foreground">{children}</blockquote>
    ),
  pre: ({ children }) => (
    <pre className="my-4 overflow-x-auto rounded-lg border bg-muted/60 p-4 font-mono text-[13px] leading-6 [&>code]:bg-transparent [&>code]:p-0">{children}</pre>
  ),
  code: ({ className, children }) => (
    <code className={className ?? "rounded bg-muted px-1.5 py-0.5 font-mono text-[0.85em]"}>{children}</code>
  ),
  table: ({ children }) => (
    <div className="my-4 overflow-x-auto rounded-lg border">
      <table className="w-full text-sm">{children}</table>
    </div>
  ),
  thead: ({ children }) => <thead className="bg-muted/60 text-left">{children}</thead>,
  th: ({ children }) => <th className="px-3 py-2 font-medium">{children}</th>,
  td: ({ children }) => <td className="border-t px-3 py-2 align-top">{children}</td>,
};

/** Renders a built-in lesson. Raw HTML in the Markdown is not rendered (react-markdown's default). */
export function LessonMarkdown({ body }: { body: string }) {
  return (
    <div className="text-[15px]">
      <Markdown remarkPlugins={[remarkGfm]} components={components}>{body}</Markdown>
    </div>
  );
}
