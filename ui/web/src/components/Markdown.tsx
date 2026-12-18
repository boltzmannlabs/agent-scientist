import { Fragment, useMemo, type ReactNode } from "react";
import { CopyLinkButton } from '@/components/boltzmann-ui/CopyLinkButton';
import { StructureLink } from '@/components/structure/StructurePreview';
import { structureSourceFromLink } from '@/lib/structure-source';
import { OutviewFile, OutputFile } from '@/components/files/OutputFile';
import { outputFileReference, type OutputFileScope } from '@/lib/output-files';
import { useProfileScope } from '@/contexts/useProfileScope';

/**
 * Lightweight markdown renderer for LLM output.
 * Handles: code blocks, inline code, bold, italic, headers, links, lists, tables, horizontal rules.
 * NOT a full CommonMark parser — optimized for typical assistant message patterns.
 *
 * `streaming` renders a blinking caret at the tail of the last block so it
 * appears to hug the final character instead of wrapping onto a new line
 * after a block element (paragraph/list/code/…).
 */
export function Markdown({
  content,
  highlightTerms,
  streaming,
  fileScope,
}: {
  content: string;
  highlightTerms?: string[];
  streaming?: boolean;
  fileScope?: OutputFileScope;
}) {
  const { profile, currentProfile } = useProfileScope();
  const search = typeof window === 'undefined' ? new URLSearchParams() : new URLSearchParams(window.location.search);
  const scope: OutputFileScope = fileScope ?? {
    profile: profile || currentProfile,
    sessionId: search.get('session_id') || search.get('resume') || undefined,
  };
  const blocks = useMemo(() => parseBlocks(content), [content]);
  const caret = streaming ? <StreamingCaret /> : null;

  return (
    <div className="min-w-0 max-w-full text-sm text-foreground leading-relaxed space-y-2">
      {blocks.map((block, i) => (
        <Block
          key={i}
          block={block}
          highlightTerms={highlightTerms}
          scope={scope}
          caret={caret && i === blocks.length - 1 ? caret : null}
        />
      ))}
      {blocks.length === 0 && caret}
    </div>
  );
}

function StreamingCaret() {
  return (
    <span
      aria-hidden
      className="inline-block w-[0.5em] h-[1em] ml-0.5 align-[-0.15em] bg-foreground/50 animate-pulse"
    />
  );
}

/* ------------------------------------------------------------------ */
/*  Types                                                              */
/* ------------------------------------------------------------------ */

type BlockNode =
  | { type: "file"; path: string }
  | { type: "code"; lang: string; content: string }
  | { type: "table"; headers: string[]; rows: string[][] }
  | { type: "heading"; level: number; content: string }
  | { type: "hr" }
  | { type: "list"; ordered: boolean; items: string[] }
  | { type: "paragraph"; content: string };

/* ------------------------------------------------------------------ */
/*  Block parser                                                       */
/* ------------------------------------------------------------------ */

function tableCells(line: string): string[] {
  return line.trim().replace(/^\|/, '').replace(/(?<!\\)\|$/, '').split(/(?<!\\)\|/).map(cell => cell.trim().replace(/\\\|/g, '|'));
}

function startsTable(header: string, divider = ''): boolean {
  const cells = tableCells(divider);
  return header.includes('|') && cells.length >= 2 && cells.every(cell => /^:?-{3,}:?$/.test(cell)) && tableCells(header).length === cells.length;
}

function parseBlocks(text: string): BlockNode[] {
  const lines = text.split("\n");
  const blocks: BlockNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    if (startsTable(line, lines[i + 1])) {
      const headers = tableCells(line);
      const rows: string[][] = [];
      i += 2;
      while (i < lines.length && lines[i].trim() && lines[i].includes('|')) {
        rows.push(tableCells(lines[i++]));
      }
      blocks.push({ type: 'table', headers, rows });
      continue;
    }

    // Fenced code block
    const fenceMatch = line.match(/^```(\w*)/);
    if (fenceMatch) {
      const lang = fenceMatch[1] || "";
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++; // skip closing ```
      const code = codeLines.join("\n");
      if (lang.toLowerCase() === "file") {
        blocks.push({ type: "file", path: code.trim() });
      } else {
        blocks.push({ type: "code", lang, content: code });
      }
      continue;
    }

    // Heading
    const headingMatch = line.match(/^(#{1,4})\s+(.+)/);
    if (headingMatch) {
      blocks.push({
        type: "heading",
        level: headingMatch[1].length,
        content: headingMatch[2],
      });
      i++;
      continue;
    }

    // Horizontal rule
    if (/^[-*_]{3,}\s*$/.test(line)) {
      blocks.push({ type: "hr" });
      i++;
      continue;
    }

    // Unordered list
    if (/^[-*+]\s/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*+]\s/.test(lines[i])) {
        items.push(lines[i].replace(/^[-*+]\s/, ""));
        i++;
      }
      blocks.push({ type: "list", ordered: false, items });
      continue;
    }

    // Ordered list
    if (/^\d+[.)]\s/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+[.)]\s/.test(lines[i])) {
        items.push(lines[i].replace(/^\d+[.)]\s/, ""));
        i++;
      }
      blocks.push({ type: "list", ordered: true, items });
      continue;
    }

    // Empty line
    if (line.trim() === "") {
      i++;
      continue;
    }

    // Paragraph — collect consecutive non-empty, non-special lines
    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !startsTable(lines[i], lines[i + 1]) &&
      !lines[i].match(/^```/) &&
      !lines[i].match(/^#{1,4}\s/) &&
      !lines[i].match(/^[-*+]\s/) &&
      !lines[i].match(/^\d+[.)]\s/) &&
      !lines[i].match(/^[-*_]{3,}\s*$/)
    ) {
      paraLines.push(lines[i]);
      i++;
    }
    if (paraLines.length > 0) {
      blocks.push({ type: "paragraph", content: paraLines.join("\n") });
    }
  }

  return blocks;
}

/* ------------------------------------------------------------------ */
/*  Block renderer                                                     */
/* ------------------------------------------------------------------ */

function Block({
  block,
  highlightTerms,
  scope,
  caret,
}: {
  block: BlockNode;
  highlightTerms?: string[];
  scope: OutputFileScope;
  caret?: ReactNode;
}) {
  switch (block.type) {
    case "file": {
      const file = outputFileReference(block.path, undefined, true);
      if (!file) {
        return (
          <pre className="rounded-xl border border-[var(--boltz-border)] bg-[var(--boltz-surface-deep)] px-3.5 py-3 text-xs font-mono leading-relaxed text-[var(--boltz-text-secondary)] overflow-x-auto">
            <code>
              {block.path}
              {caret}
            </code>
          </pre>
        );
      }
      return (
        <div className="flex flex-wrap items-center gap-2">
          <OutputFile file={file} scope={scope} />
          {caret}
        </div>
      );
    }
    case 'table':
      return <div className="overflow-x-auto"><table className="w-full border-collapse text-[12.5px] tabular-nums">
        <thead><tr>{block.headers.map((cell, index) => <th key={index} className="border-b border-[var(--boltz-border)] px-2.5 py-2 text-left font-mono text-[11px] font-medium text-[var(--boltz-text-muted)]"><InlineContent text={cell} highlightTerms={highlightTerms} scope={scope} /></th>)}</tr></thead>
        <tbody>{block.rows.map((row, index) => <tr key={index}>{block.headers.map((_, column) => <td key={column} className="border-b border-[var(--boltz-border)] px-2.5 py-2.5 align-top text-[var(--boltz-text)]"><InlineContent text={row[column] || ''} highlightTerms={highlightTerms} scope={scope} /></td>)}</tr>)}</tbody>
      </table>{caret}</div>;
    case "code":
      return (
        <pre className="rounded-xl border border-[var(--boltz-border)] bg-[var(--boltz-surface-deep)] px-3.5 py-3 text-xs font-mono leading-relaxed text-[var(--boltz-text-secondary)] overflow-x-auto">
          <code>
            {block.content}
            {caret}
          </code>
        </pre>
      );

    case "heading": {
      const Tag = `h${Math.min(block.level, 4)}` as "h1" | "h2" | "h3" | "h4";
      const sizes: Record<string, string> = {
        h1: "text-base font-bold",
        h2: "text-sm font-bold",
        h3: "text-sm font-semibold",
        h4: "text-sm font-medium",
      };
      return (
        <Tag className={sizes[Tag]}>
          <InlineContent text={block.content} highlightTerms={highlightTerms} scope={scope} />
          {caret}
        </Tag>
      );
    }

    case "hr":
      return (
        <>
          <hr className="border-border" />
          {caret}
        </>
      );

    case "list": {
      const Tag = block.ordered ? "ol" : "ul";
      const last = block.items.length - 1;
      return (
        <Tag
          className={`space-y-0.5 ${block.ordered ? "list-decimal" : "list-disc"} pl-5 text-sm`}
        >
          {block.items.map((item, i) => (
            <li key={i}>
              <InlineContent text={item} highlightTerms={highlightTerms} scope={scope} />
              {i === last ? caret : null}
            </li>
          ))}
        </Tag>
      );
    }

    case "paragraph":
      return (
        <p>
          <InlineContent text={block.content} highlightTerms={highlightTerms} scope={scope} />
          {caret}
        </p>
      );
  }
}

/* ------------------------------------------------------------------ */
/*  Inline parser + renderer                                           */
/* ------------------------------------------------------------------ */

type InlineNode =
  | { type: "text"; content: string }
  | { type: "code"; content: string }
  | { type: "bold"; content: string }
  | { type: "italic"; content: string }
  | { type: "link"; text: string; href: string }
  | { type: "br" };

function parseInline(text: string): InlineNode[] {
  const nodes: InlineNode[] = [];
  // Pattern priority: code > link > bold > italic > bare URL > line break
  const pattern =
    /(`[^`]+`)|(\[([^\]]+)\]\(([^)]+)\))|(\*\*([^*]+)\*\*)|(\*([^*]+)\*)|(\bhttps?:\/\/[^\s<>)\]]+)|(\n)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push({ type: "text", content: text.slice(lastIndex, match.index) });
    }

    if (match[1]) {
      // Inline code
      nodes.push({ type: "code", content: match[1].slice(1, -1) });
    } else if (match[2]) {
      // [text](url) link
      nodes.push({ type: "link", text: match[3], href: match[4] });
    } else if (match[5]) {
      // **bold**
      nodes.push({ type: "bold", content: match[6] });
    } else if (match[7]) {
      // *italic*
      nodes.push({ type: "italic", content: match[8] });
    } else if (match[9]) {
      // Bare URL
      nodes.push({ type: "link", text: match[9], href: match[9] });
    } else if (match[10]) {
      // Line break within paragraph
      nodes.push({ type: "br" });
    }

    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < text.length) {
    nodes.push({ type: "text", content: text.slice(lastIndex) });
  }

  return nodes;
}

const BARE_FILE_PATH_RE =
  /(^|[\s([{"':])((?:\/(?:[A-Za-z0-9._+-]+\/)+[A-Za-z0-9._+-]+\.[A-Za-z0-9]{1,12})|(?:[A-Za-z]:[\\/](?:[^\\\s"'<>|()]+[\\/])+[^\\\s"'<>|()]+\.[A-Za-z0-9]{1,12}))(?=$|[\s)\]}"',;:!?])/g;

function renderTextWithFilePaths(
  text: string,
  highlightTerms: string[] | undefined,
  scope: OutputFileScope,
  keyPrefix: number,
): ReactNode {
  const parts: ReactNode[] = [];
  BARE_FILE_PATH_RE.lastIndex = 0;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let partIdx = 0;

  while ((match = BARE_FILE_PATH_RE.exec(text)) !== null) {
    const prefix = match[1];
    const candidate = match[2];
    const candidateStart = match.index + prefix.length;

    const skipCandidate =
      /^\/api\//i.test(candidate) ||
      /[\\/]cache[\\/]spillover[\\/]/i.test(candidate);
    const outputFile = skipCandidate ? null : outputFileReference(candidate);

    if (outputFile) {
      if (candidateStart > lastIndex) {
        parts.push(
          <HighlightedText
            key={`${keyPrefix}-t-${partIdx++}`}
            text={text.slice(lastIndex, candidateStart)}
            terms={highlightTerms}
          />,
        );
      }
      parts.push(
        <OutviewFile
          key={`${keyPrefix}-f-${partIdx++}`}
          file={outputFile}
          scope={scope}
          Opens={false}
          showInFiles
        />,
      );
      lastIndex = candidateStart + candidate.length;
    }
  }

  if (parts.length === 0) {
    return (
      <HighlightedText
        key={keyPrefix}
        text={text}
        terms={highlightTerms}
      />
    );
  }
  if (lastIndex < text.length) {
    parts.push(
      <HighlightedText
        key={`${keyPrefix}-t-${partIdx++}`}
        text={text.slice(lastIndex)}
        terms={highlightTerms}
      />,
    );
  }
  return <Fragment key={keyPrefix}>{parts}</Fragment>;
}

function InlineContent({
  text,
  highlightTerms,
  scope,
}: {
  text: string;
  highlightTerms?: string[];
  scope: OutputFileScope;
}) {
  const nodes = useMemo(() => parseInline(text), [text]);

  return (
    <>
      {nodes.map((node, i) => {
        switch (node.type) {
          case "text":
            return renderTextWithFilePaths(node.content, highlightTerms, scope, i);
          case "code":
            {
              const isAbsoluteFilePath = /^(?:\/|[a-z]:[\\/]|file:|sandbox:)/i.test(node.content) && /\.[^/\\]+$/.test(node.content) && !/[\\/]cache[\\/]spillover[\\/]/i.test(node.content);
              const outputFile = isAbsoluteFilePath ? outputFileReference(node.content) : null;
              if (outputFile) {
                return <OutviewFile key={i} file={outputFile} scope={scope} Opens={false} showInFiles />;
              }
            }
            return (
              <code
                key={i}
                className="bg-secondary/60 px-1.5 py-0.5 text-xs font-mono text-primary/90"
              >
                {node.content}
              </code>
            );
          case "bold":
            return (
              <strong key={i} className="font-semibold">
                <HighlightedText text={node.content} terms={highlightTerms} />
              </strong>
            );
          case "italic":
            return (
              <em key={i}>
                <HighlightedText text={node.content} terms={highlightTerms} />
              </em>
            );
          case "link": {
            if (structureSourceFromLink(node.href, typeof window === 'undefined' ? undefined : window.location.origin)) {
              return <StructureLink key={i} href={node.href}>{node.text}</StructureLink>;
            }
            // Security: only render http(s)/mailto links. Other schemes
            // (javascript:, data:, vbscript:) are dropped to plain text so a
            // crafted link in agent/message content can't execute on click.
            const href = node.href.trim();
            const linkedFile = /^(?:\/|[a-z]:[\\/]|file:|sandbox:)/i.test(href)
              ? outputFileReference(href, typeof window === 'undefined' ? undefined : window.location.origin, false)
              : null;
            if (linkedFile) {
              return <OutviewFile key={i} file={linkedFile} scope={scope} Opens={false} showInFiles />;
            }
            if (!/^(https?:|mailto:)/i.test(href)) {
              return (
                <HighlightedText
                  key={i}
                  text={node.text}
                  terms={highlightTerms}
                />
              );
            }
            return (
              <span key={i} className="inline-flex items-baseline gap-1 max-w-full flex-wrap">
                <a
                  href={href}
                  target="_blank"
                  rel="noreferrer"
                  className="[overflow-wrap:anywhere] text-primary underline underline-offset-2 decoration-primary/30 hover:decoration-primary/60 transition-colors"
                >
                  {node.text}
                </a>
                {/^https?:/i.test(href) && <CopyLinkButton value={href} />}
              </span>
            );
          }
          case "br":
            return <br key={i} />;
        }
      })}
    </>
  );
}

/** Highlight search terms within a plain text string. */
function HighlightedText({ text, terms }: { text: string; terms?: string[] }) {
  if (!terms || terms.length === 0) return <>{text}</>;

  // Build a regex that matches any of the search terms (case-insensitive)
  const escaped = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const regex = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts = text.split(regex);

  return (
    <>
      {parts.map((part, i) =>
        regex.test(part) ? (
          <mark key={i} className="bg-warning/30 text-warning px-0.5">
            {part}
          </mark>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}
