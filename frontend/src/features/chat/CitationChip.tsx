import React from "react";
import { Citation } from "./askApi";

export interface CitationChipProps {
  citation: Citation;
  onClick: (citation: Citation) => void;
}

export const CitationChip: React.FC<CitationChipProps> = ({
  citation,
  onClick,
}) => {
  const pageLabel =
    citation.page_end > citation.page_start
      ? `pp. ${citation.page_start}–${citation.page_end}`
      : `p. ${citation.page_start}`;

  return (
    <button
      type="button"
      onClick={() => onClick(citation)}
      title={`${citation.document_title} · ${pageLabel}`}
      aria-label={`View source ${citation.number}: ${citation.document_title}, ${pageLabel}`}
      className="citation-chip"
    >
      {citation.number}
    </button>
  );
};
