import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Components } from "react-markdown";

const mdComponents: Components = {
  p({ children }) {
    return <p className="mb-2 last:mb-0 leading-relaxed">{children}</p>;
  },
  h1({ children }) {
    return <h1 className="text-base font-bold mb-2 mt-4 first:mt-0 leading-snug">{children}</h1>;
  },
  h2({ children }) {
    return <h2 className="text-sm font-bold mb-2 mt-3 first:mt-0 leading-snug">{children}</h2>;
  },
  h3({ children }) {
    return <h3 className="text-sm font-semibold mb-1 mt-2 first:mt-0">{children}</h3>;
  },
  ul({ children }) {
    return <ul className="list-disc pl-4 mb-2 space-y-0.5">{children}</ul>;
  },
  ol({ children }) {
    return <ol className="list-decimal pl-4 mb-2 space-y-0.5">{children}</ol>;
  },
  li({ children }) {
    return <li className="leading-relaxed">{children}</li>;
  },
  strong({ children }) {
    return <strong className="font-semibold">{children}</strong>;
  },
  em({ children }) {
    return <em className="italic opacity-90">{children}</em>;
  },
  blockquote({ children }) {
    return (
      <blockquote className="border-l-2 border-current/40 pl-3 mb-2 opacity-80 italic">
        {children}
      </blockquote>
    );
  },
  // Override <pre> to a transparent wrapper — block code styling is handled below
  pre({ children }) {
    return <>{children}</>;
  },
  code({ className, children }) {
    const isBlock = Boolean(className);
    if (isBlock) {
      return (
        <pre className="rounded-lg bg-black/10 dark:bg-white/10 px-3 py-2.5 mb-2 overflow-x-auto text-xs font-mono leading-relaxed">
          <code>{children}</code>
        </pre>
      );
    }
    return (
      <code className="font-mono text-[0.8em] bg-black/10 dark:bg-white/10 rounded px-1 py-0.5">
        {children}
      </code>
    );
  },
  a({ href, children }) {
    return (
      <a
        href={href}
        className="underline underline-offset-2 opacity-80 hover:opacity-100"
        target="_blank"
        rel="noopener noreferrer"
      >
        {children}
      </a>
    );
  },
  hr() {
    return <hr className="border-current/20 my-3" />;
  },
  table({ children }) {
    return (
      <div className="overflow-x-auto mb-2">
        <table className="w-full text-xs border-collapse">{children}</table>
      </div>
    );
  },
  thead({ children }) {
    return <thead>{children}</thead>;
  },
  tbody({ children }) {
    return <tbody>{children}</tbody>;
  },
  tr({ children }) {
    return <tr className="border-b border-current/10 last:border-0">{children}</tr>;
  },
  th({ children }) {
    return (
      <th className="text-left px-2 py-1 font-semibold bg-black/5 dark:bg-white/5 border border-current/10">
        {children}
      </th>
    );
  },
  td({ children }) {
    return <td className="px-2 py-1 border border-current/10">{children}</td>;
  },
};

export function MarkdownContent({ content }: { content: string }) {
  return (
    <div className="text-sm">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={mdComponents}>
        {content}
      </ReactMarkdown>
    </div>
  );
}
