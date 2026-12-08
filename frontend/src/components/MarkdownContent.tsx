"use client";

import React from "react";

interface MarkdownContentProps {
  text: string;
  variant?: "light" | "dark";
}

function renderInline(
  line: string,
  keyPrefix: string,
  variant: "light" | "dark"
): React.ReactNode[] {
  const tokenRegex = /(\[[^\]]+\]\(https?:\/\/[^\s)]+\)|\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  const parts = line.split(tokenRegex);

  const linkClass =
    variant === "dark"
      ? "text-blue-200 underline underline-offset-2 hover:text-white break-all"
      : "text-blue-600 underline underline-offset-2 hover:text-blue-700 break-all";
  const strongClass =
    variant === "dark" ? "font-semibold text-white" : "font-semibold text-slate-900";
  const emClass =
    variant === "dark" ? "italic text-indigo-100" : "italic text-slate-600";
  const codeClass =
    variant === "dark"
      ? "px-1.5 py-0.5 rounded bg-white/15 text-white font-mono text-[11px]"
      : "px-1.5 py-0.5 rounded bg-slate-100 text-indigo-950 font-mono text-[11px] border border-slate-200";

  return parts.map((part, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (!part) return null;

    const linkMatch = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (linkMatch) {
      return (
        <a
          key={key}
          href={linkMatch[2]}
          target="_blank"
          rel="noreferrer"
          className={linkClass}
        >
          {linkMatch[1]}
        </a>
      );
    }

    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={key} className={strongClass}>
          {renderInline(part.slice(2, -2), `${key}-b`, variant)}
        </strong>
      );
    }

    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={key} className={emClass}>
          {part.slice(1, -1)}
        </em>
      );
    }

    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code key={key} className={codeClass}>
          {part.slice(1, -1)}
        </code>
      );
    }

    return <React.Fragment key={key}>{part}</React.Fragment>;
  });
}

export function MarkdownContent({ text, variant = "light" }: MarkdownContentProps) {
  const lines = text.split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let listItems: string[] = [];

  const headingClass =
    variant === "dark"
      ? "font-semibold text-white text-sm mt-2 mb-0.5"
      : "font-semibold text-slate-900 text-sm mt-2 mb-0.5";

  const flushList = (keyBase: number) => {
    if (listItems.length === 0) return;
    blocks.push(
      <ul key={`list-${keyBase}`} className="list-disc pl-5 space-y-1 my-1.5">
        {listItems.map((item, idx) => (
          <li key={`li-${keyBase}-${idx}`}>
            {renderInline(item, `li-${keyBase}-${idx}`, variant)}
          </li>
        ))}
      </ul>
    );
    listItems = [];
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();

    if (/^[-*]\s+/.test(trimmed)) {
      listItems.push(trimmed.replace(/^[-*]\s+/, ""));
      return;
    }

    flushList(idx);

    if (!trimmed) {
      blocks.push(<div key={`sp-${idx}`} className="h-1.5" />);
      return;
    }

    const headingMatch = trimmed.match(/^#{1,3}\s+(.*)$/);
    if (headingMatch) {
      blocks.push(
        <h4 key={`hd-${idx}`} className={headingClass}>
          {renderInline(headingMatch[1], `hd-${idx}`, variant)}
        </h4>
      );
      return;
    }

    blocks.push(
      <p key={`p-${idx}`} className="leading-relaxed">
        {renderInline(trimmed, `p-${idx}`, variant)}
      </p>
    );
  });

  flushList(lines.length);

  return <div className="space-y-1">{blocks}</div>;
}
