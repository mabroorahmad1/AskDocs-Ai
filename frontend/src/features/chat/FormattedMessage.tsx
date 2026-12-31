import React from "react";
import { Citation } from "./askApi";
import { CitationChip } from "./CitationChip";

interface FormattedMessageProps {
  content: string;
  citations: Citation[];
  onCitationClick: (citation: Citation) => void;
}

export const FormattedMessage: React.FC<FormattedMessageProps> = ({
  content,
  citations,
  onCitationClick,
}) => {
  const citMap = new Map<number, Citation>();
  citations.forEach((c) => citMap.set(c.number, c));

  // Cleans up stray spaces before punctuation around citations, e.g. "[1] ." -> "[1]."
  const cleanInlinePunctuation = (str: string): string => {
    return str
      .replace(/\[(\d+)\]\s+([.,;:!?۔،؛؟])/g, "[$1]$2")
      .replace(/([.,;:!?۔،؛؟])\s+\[(\d+)\]/g, "$1 [$2]");
  };

  // Parses inline spans: bold, italic, code, links, and citations
  const renderInline = (rawText: string, keyPrefix: string): React.ReactNode[] => {
    const text = cleanInlinePunctuation(rawText);
    // Regex matching: citations, bold, code, links, italic
    const TOKEN_REGEX = /(\[\d+\]|\*\*[^*]+?\*\*|__[^_]+?__|`[^`]+?`|\[[^\]]+\]\([^)]+\)|\*[^*]+?\*|_[^_]+?_)/g;
    const parts = text.split(TOKEN_REGEX);

    return parts.map((part, index) => {
      const partKey = `${keyPrefix}-inline-${index}`;
      if (!part) return null;

      // 1. Citation: [1], [2]
      const citMatch = part.match(/^\[(\d+)\]$/);
      if (citMatch) {
        const num = parseInt(citMatch[1], 10);
        const cit = citMap.get(num);
        if (cit) {
          return (
            <CitationChip
              key={partKey}
              citation={cit}
              onClick={onCitationClick}
            />
          );
        }
        return (
          <span key={partKey} className="citation-chip citation-chip--orphan">
            {num}
          </span>
        );
      }

      // 2. Bold: **text** or __text__
      if (
        (part.startsWith("**") && part.endsWith("**") && part.length >= 4) ||
        (part.startsWith("__") && part.endsWith("__") && part.length >= 4)
      ) {
        const inner = part.slice(2, -2);
        return (
          <strong key={partKey} className="message__strong">
            {renderInline(inner, `${partKey}-b`)}
          </strong>
        );
      }

      // 3. Inline code: `code`
      if (part.startsWith("`") && part.endsWith("`") && part.length >= 2) {
        const inner = part.slice(1, -1);
        return (
          <code key={partKey} className="code-inline">
            {inner}
          </code>
        );
      }

      // 4. Link: [label](url)
      const linkMatch = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
      if (linkMatch) {
        const [, label, url] = linkMatch;
        return (
          <a
            key={partKey}
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="message__link"
          >
            {label}
          </a>
        );
      }

      // 5. Italic: *text* or _text_
      if (
        (part.startsWith("*") && part.endsWith("*") && part.length >= 2) ||
        (part.startsWith("_") && part.endsWith("_") && part.length >= 2)
      ) {
        const inner = part.slice(1, -1);
        return (
          <em key={partKey} className="message__em">
            {renderInline(inner, `${partKey}-i`)}
          </em>
        );
      }

      // Plain text fragment
      return <React.Fragment key={partKey}>{part}</React.Fragment>;
    });
  };

  // Block parser
  const renderBlocks = (): React.ReactNode[] => {
    const lines = content.replace(/\r\n/g, "\n").split("\n");
    const blocks: React.ReactNode[] = [];
    let i = 0;

    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();

      // Empty line -> skip
      if (!trimmed) {
        i++;
        continue;
      }

      // 1. Code Block: ```
      if (trimmed.startsWith("```")) {
        const codeLines: string[] = [];
        i++;
        while (i < lines.length && !lines[i].trim().startsWith("```")) {
          codeLines.push(lines[i]);
          i++;
        }
        if (i < lines.length) i++; // consume closing ```
        blocks.push(
          <pre key={`block-code-${i}`} className="message__code-block">
            <code>{codeLines.join("\n")}</code>
          </pre>
        );
        continue;
      }

      // 2. Table Block: | col | col |
      if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
        const tableLines: string[] = [];
        while (
          i < lines.length &&
          lines[i].trim().startsWith("|") &&
          lines[i].trim().endsWith("|")
        ) {
          tableLines.push(lines[i].trim());
          i++;
        }

        if (tableLines.length >= 2) {
          const headerCols = tableLines[0]
            .slice(1, -1)
            .split("|")
            .map((c) => c.trim());
          const rows = tableLines.slice(2).map((r) =>
            r
              .slice(1, -1)
              .split("|")
              .map((c) => c.trim())
          );

          blocks.push(
            <div key={`block-table-${i}`} className="message__table-wrap">
              <table className="message__table">
                <thead>
                  <tr>
                    {headerCols.map((c, colIdx) => (
                      <th key={`th-${colIdx}`}>
                        {renderInline(c, `th-${i}-${colIdx}`)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row, rowIdx) => (
                    <tr key={`tr-${rowIdx}`}>
                      {row.map((cell, cellIdx) => (
                        <td key={`td-${cellIdx}`}>
                          {renderInline(cell, `td-${i}-${rowIdx}-${cellIdx}`)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
          continue;
        }
      }

      // 3. Headings: #, ##, ###, ####
      const headingMatch = trimmed.match(/^(#{1,6})\s+(.+)$/);
      if (headingMatch) {
        const level = headingMatch[1].length;
        const headingText = headingMatch[2];
        const headingContent = renderInline(headingText, `h-${i}`);

        if (level === 1) {
          blocks.push(
            <h3 key={`h-${i}`} dir="auto" className="message__heading message__heading--h1">
              {headingContent}
            </h3>
          );
        } else if (level === 2) {
          blocks.push(
            <h3 key={`h-${i}`} dir="auto" className="message__heading message__heading--h2">
              {headingContent}
            </h3>
          );
        } else if (level === 3) {
          blocks.push(
            <h4 key={`h-${i}`} dir="auto" className="message__heading message__heading--h3">
              {headingContent}
            </h4>
          );
        } else {
          blocks.push(
            <h5 key={`h-${i}`} dir="auto" className="message__heading message__heading--h4">
              {headingContent}
            </h5>
          );
        }
        i++;
        continue;
      }

      // 4. Blockquote: > text
      if (trimmed.startsWith("> ")) {
        const quoteLines: string[] = [];
        while (i < lines.length && lines[i].trim().startsWith(">")) {
          quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
          i++;
        }
        blocks.push(
          <blockquote key={`quote-${i}`} dir="auto" className="message__blockquote">
            {renderInline(quoteLines.join(" "), `quote-text-${i}`)}
          </blockquote>
        );
        continue;
      }

      // 5. Horizontal rule: ---, ***
      if (/^(---|___|\*\*\*)$/.test(trimmed)) {
        blocks.push(<hr key={`hr-${i}`} className="message__divider" />);
        i++;
        continue;
      }

      // 6. Unordered List (*, -, +)
      const ulMatch = trimmed.match(/^[-*+]\s+(.*)$/);
      if (ulMatch) {
        const items: string[] = [];
        while (i < lines.length) {
          const l = lines[i].trim();
          const match = l.match(/^[-*+]\s+(.*)$/);
          if (match) {
            items.push(match[1]);
            i++;
          } else if (l === "") {
            // Check if next non-empty line continues list
            let peek = i + 1;
            while (peek < lines.length && lines[peek].trim() === "") peek++;
            if (peek < lines.length && /^[-*+]\s+/.test(lines[peek].trim())) {
              i = peek;
            } else {
              break;
            }
          } else {
            // Multi-line item continuation
            if (
              items.length > 0 &&
              !l.startsWith("#") &&
              !l.startsWith(">") &&
              !l.startsWith("```") &&
              !l.startsWith("|") &&
              !/^\d+[\.\)]\s+/.test(l)
            ) {
              items[items.length - 1] += " " + l;
              i++;
            } else {
              break;
            }
          }
        }
        blocks.push(
          <ul key={`ul-${i}`} dir="auto" className="message__list message__list--unordered">
            {items.map((item, itemIdx) => (
              <li key={`ul-item-${itemIdx}`} dir="auto" className="message__list-item">
                {renderInline(item, `ul-${i}-${itemIdx}`)}
              </li>
            ))}
          </ul>
        );
        continue;
      }

      // 7. Ordered List (1., 2., etc.)
      const olMatch = trimmed.match(/^(\d+)[\.\)]\s+(.*)$/);
      if (olMatch) {
        const items: string[] = [];
        while (i < lines.length) {
          const l = lines[i].trim();
          const match = l.match(/^(\d+)[\.\)]\s+(.*)$/);
          if (match) {
            items.push(match[2]);
            i++;
          } else if (l === "") {
            let peek = i + 1;
            while (peek < lines.length && lines[peek].trim() === "") peek++;
            if (peek < lines.length && /^(\d+)[\.\)]\s+/.test(lines[peek].trim())) {
              i = peek;
            } else {
              break;
            }
          } else {
            if (
              items.length > 0 &&
              !l.startsWith("#") &&
              !l.startsWith(">") &&
              !l.startsWith("```") &&
              !l.startsWith("|") &&
              !/^[-*+]\s+/.test(l)
            ) {
              items[items.length - 1] += " " + l;
              i++;
            } else {
              break;
            }
          }
        }
        blocks.push(
          <ol key={`ol-${i}`} dir="auto" className="message__list message__list--ordered">
            {items.map((item, itemIdx) => (
              <li key={`ol-item-${itemIdx}`} dir="auto" className="message__list-item">
                {renderInline(item, `ol-${i}-${itemIdx}`)}
              </li>
            ))}
          </ol>
        );
        continue;
      }

      // 8. Regular paragraph
      const paragraphLines: string[] = [];
      while (
        i < lines.length &&
        lines[i].trim() !== "" &&
        !lines[i].trim().startsWith("#") &&
        !lines[i].trim().startsWith("```") &&
        !lines[i].trim().startsWith(">") &&
        !/^[-*+]\s+/.test(lines[i].trim()) &&
        !/^\d+[\.\)]\s+/.test(lines[i].trim()) &&
        !/^(---|___|\*\*\*)$/.test(lines[i].trim())
      ) {
        paragraphLines.push(lines[i].trim());
        i++;
      }

      if (paragraphLines.length > 0) {
        blocks.push(
          <p key={`p-${i}`} dir="auto" className="message__paragraph">
            {renderInline(paragraphLines.join(" "), `p-${i}`)}
          </p>
        );
      }
    }

    return blocks;
  };

  return <div className="message__formatted">{renderBlocks()}</div>;
};

