import React from "react";
import { FileText, Globe, Trash2 } from "lucide-react";
import { formatBytes } from "@/shared/lib/formatters";
import { StatusChip } from "@/shared/ui/StatusChip";
import { DocumentItem } from "./documentsApi";

export interface DocumentListProps {
  documents: DocumentItem[];
  selectedIds: string[];
  onToggleSelect: (id: string) => void;
  onDelete: (id: string) => Promise<void>;
}

export const DocumentList: React.FC<DocumentListProps> = ({
  documents,
  selectedIds,
  onToggleSelect,
  onDelete,
}) => {
  if (documents.length === 0) {
    return (
      <div className="library__empty">
        No documents in this session yet.
      </div>
    );
  }

  return (
    <ul className="document-list" role="list">
      {documents.map((doc) => {
        const isSelected = selectedIds.includes(doc.id);
        const isReady = doc.status === "ready";
        return (
          <li
            key={doc.id}
            data-selected={isSelected ? "true" : undefined}
            className="document-row"
          >
            <label
              className="document-row__label"
              data-disabled={!isReady ? "true" : undefined}
            >
              <input
                type="checkbox"
                checked={isSelected}
                onChange={() => onToggleSelect(doc.id)}
                disabled={!isReady}
                aria-label={`Include ${doc.title} in search scope`}
                className="document-row__checkbox"
              />
              {doc.content_type?.includes("source=web") ? (
                <Globe size={16} className="document-row__icon" aria-hidden="true" />
              ) : (
                <FileText size={16} className="document-row__icon" aria-hidden="true" />
              )}
              <span className="document-row__text">
                <span className="document-row__title" title={doc.title}>
                  {doc.title}
                </span>
                <span className="document-row__meta">
                  {doc.page_count > 0 ? `${doc.page_count} p · ` : ""}
                  {formatBytes(doc.size_bytes)} · {doc.chunks_total} chunks
                </span>
              </span>
            </label>

            <div className="document-row__actions">
              <StatusChip status={doc.status} />
              <button
                type="button"
                onClick={() => onDelete(doc.id)}
                aria-label={`Delete ${doc.title}`}
                className="icon-button icon-button--danger document-row__delete"
              >
                <Trash2 size={14} />
              </button>
            </div>
          </li>
        );
      })}
    </ul>
  );
};
