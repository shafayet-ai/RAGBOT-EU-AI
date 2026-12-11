"use client";

import React from "react";
import type { Citation } from "@/lib/api";

interface MarkdownAnswerProps {
  content: string;
  sources?: Citation[];
  onSelectCitation?: (citation: Citation) => void;
}

const INLINE_TOKEN_RE =
  /(\[([0-9]+)\]|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|\*\*([^*]+)\*\*|`([^`]+)`|\*([^*]+)\*)/g;

function renderInline(
  text: string,
  citationsByNumber: Map<number, Citation>,
  onSelectCitation?: (citation: Citation) => void,
  keyPrefix = "in",
): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let partIndex = 0;
  INLINE_TOKEN_RE.lastIndex = 0;

  while ((match = INLINE_TOKEN_RE.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }
    const [full, , citationNum, linkLabel, linkHref, boldText, codeText, italicText] =
      match;
    const key = `${keyPrefix}-${partIndex++}`;

    if (citationNum !== undefined) {
      const num = Number(citationNum);
      const citation = citationsByNumber.get(num);
      if (citation && onSelectCitation) {
        nodes.push(
          <button
            key={key}
            type="button"
            onClick={() => onSelectCitation(citation)}
            title={citation.title}
            className="mx-0.5 inline-flex items-center rounded-md border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 align-baseline font-mono text-[11px] font-semibold text-brand transition hover:bg-emerald-100"
          >
            [{num}]
          </button>,
        );
      } else {
        nodes.push(
          <span
            key={key}
            className="mx-0.5 inline-flex items-center rounded-md bg-slate-100 px-1 py-0.5 font-mono text-[11px] text-slate-600"
          >
            {full}
          </span>,
        );
      }
    } else if (linkLabel !== undefined && linkHref !== undefined) {
      nodes.push(
        <a
          key={key}
          href={linkHref}
          target="_blank"
          rel="noopener noreferrer"
          className="font-medium text-brand underline decoration-emerald-300 underline-offset-2 hover:text-emerald-900"
        >
          {linkLabel}
        </a>,
      );
    } else if (boldText !== undefined) {
      nodes.push(
        <strong key={key} className="font-semibold text-ink">
          {renderInline(boldText, citationsByNumber, onSelectCitation, `${key}-b`)}
        </strong>,
      );
    } else if (codeText !== undefined) {
      nodes.push(
        <code
          key={key}
          className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[12px] text-slate-800"
        >
          {codeText}
        </code>,
      );
    } else if (italicText !== undefined) {
      nodes.push(
        <em key={key} className="italic">
          {italicText}
        </em>,
      );
    } else {
      nodes.push(full);
    }

    lastIndex = match.index + full.length;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }
  return nodes;
}

function parseTableRow(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

function isTableSeparator(line: string): boolean {
  return /^\|?(\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?$/.test(line.trim());
}

export default function MarkdownAnswer({
  content,
  sources = [],
  onSelectCitation,
}: MarkdownAnswerProps) {
  const citationsByNumber = new Map<number, Citation>();
  for (const source of sources) {
    if (source.citation_number > 0) {
      citationsByNumber.set(source.citation_number, source);
    }
  }

  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let i = 0;
  let blockKey = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i++;
      continue;
    }

    // Markdown heading
    const headingMatch = /^(#{1,3})\s+(.+)$/.exec(trimmed);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const text = headingMatch[2];
      const cls =
        level === 1
          ? "mt-3 text-base font-semibold text-ink"
          : level === 2
            ? "mt-3 text-sm font-semibold text-ink"
            : "mt-2 text-sm font-medium text-ink";
      blocks.push(
        <p key={`h-${blockKey++}`} className={cls}>
          {renderInline(text, citationsByNumber, onSelectCitation, `h-${blockKey}`)}
        </p>,
      );
      i++;
      continue;
    }

    // Markdown table
    if (
      trimmed.includes("|") &&
      i + 1 < lines.length &&
      isTableSeparator(lines[i + 1])
    ) {
      const headers = parseTableRow(lines[i]);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().includes("|")) {
        rows.push(parseTableRow(lines[i]));
        i++;
      }
      blocks.push(
        <div
          key={`tbl-${blockKey++}`}
          className="my-2 overflow-x-auto rounded-xl border border-slate-200"
        >
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-700">
              <tr>
                {headers.map((header, idx) => (
                  <th key={idx} className="px-3 py-2 font-semibold">
                    {renderInline(
                      header,
                      citationsByNumber,
                      onSelectCitation,
                      `th-${blockKey}-${idx}`,
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((row, rIdx) => (
                <tr key={rIdx}>
                  {row.map((cell, cIdx) => (
                    <td key={cIdx} className="px-3 py-2 text-slate-700">
                      {renderInline(
                        cell,
                        citationsByNumber,
                        onSelectCitation,
                        `td-${blockKey}-${rIdx}-${cIdx}`,
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }

    // Unordered list
    if (/^[-*•]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*•]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*•]\s+/, ""));
        i++;
      }
      blocks.push(
        <ul
          key={`ul-${blockKey++}`}
          className="my-1.5 list-disc space-y-1 pl-5 text-sm leading-7 text-slate-700"
        >
          {items.map((item, idx) => (
            <li key={idx}>
              {renderInline(
                item,
                citationsByNumber,
                onSelectCitation,
                `li-${blockKey}-${idx}`,
              )}
            </li>
          ))}
        </ul>,
      );
      continue;
    }

    // Ordered list
    if (/^\d+[.)]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+[.)]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+[.)]\s+/, ""));
        i++;
      }
      blocks.push(
        <ol
          key={`ol-${blockKey++}`}
          className="my-1.5 list-decimal space-y-1 pl-5 text-sm leading-7 text-slate-700"
        >
          {items.map((item, idx) => (
            <li key={idx}>
              {renderInline(
                item,
                citationsByNumber,
                onSelectCitation,
                `oli-${blockKey}-${idx}`,
              )}
            </li>
          ))}
        </ol>,
      );
      continue;
    }

    // Paragraph
    const paragraphLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^(#{1,3})\s+/.test(lines[i].trim()) &&
      !/^[-*•]\s+/.test(lines[i].trim()) &&
      !/^\d+[.)]\s+/.test(lines[i].trim())
    ) {
      paragraphLines.push(lines[i]);
      i++;
    }
    const paragraphText = paragraphLines.join("\n");
    blocks.push(
      <p
        key={`p-${blockKey++}`}
        className="whitespace-pre-wrap text-sm leading-7 text-slate-700"
      >
        {renderInline(
          paragraphText,
          citationsByNumber,
          onSelectCitation,
          `p-${blockKey}`,
        )}
      </p>,
    );
  }

  return <div className="space-y-2">{blocks}</div>;
}
