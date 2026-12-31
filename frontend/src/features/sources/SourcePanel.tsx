import React from "react";
import { Citation } from "@/features/chat";
import { Sheet } from "@/shared/ui/Sheet";
import { isRtlText } from "@/shared/lib/formatters";

export interface SourcePanelProps {
  citation: Citation | null;
  onClose: () => void;
}

export const SourcePanel: React.FC<SourcePanelProps> = ({
  citation,
  onClose,
}) => {
  if (!citation) return null;

  const pageLabel =
    citation.page_end > citation.page_start
      ? `Pages ${citation.page_start}–${citation.page_end}`
      : `Page ${citation.page_start}`;

  return (
    <Sheet
      open={Boolean(citation)}
      onClose={onClose}
      ariaLabel={`Source citation ${citation.number}`}
      title={
        <>
          Source passage
          <span className="number-badge">{citation.number}</span>
        </>
      }
    >
      <div className="source-detail">
        <div className="source-detail__doc">
          <h3 className="source-detail__title">{citation.document_title}</h3>
          <div className="source-detail__meta">
            <span>{pageLabel}</span>
            <span>·</span>
            <span>Verified in-session excerpt</span>
          </div>
        </div>

        <blockquote
          dir={isRtlText(citation.quote) ? "rtl" : "auto"}
          className={`source-detail__passage${
            isRtlText(citation.quote) ? " source-detail__passage--rtl" : ""
          }`}
        >
          <mark>{citation.quote}</mark>
        </blockquote>

        <p className="source-detail__note">
          Retrieved from your active ephemeral session and verified by the
          server. Permanently purged when the session ends or expires.
        </p>
      </div>
    </Sheet>
  );
};
