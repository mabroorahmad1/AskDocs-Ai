import React from "react";
import { Code2, X } from "lucide-react";
import { UploadDropzone } from "./UploadDropzone";
import { WebScraperBox } from "./WebScraperBox";
import { DocumentList } from "./DocumentList";
import { DocumentItem } from "./documentsApi";

export interface LibraryPaneProps {
  documents: DocumentItem[];
  selectedIds: string[];
  onToggleSelect: (id: string) => void;
  onClearSelection: () => void;
  uploading: boolean;
  scraping?: boolean;
  uploadProgress?: number;
  onUpload: (file: File) => Promise<void>;
  onScrapeUrl?: (url: string) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
  onOpenWidgetModal?: () => void;
  onClose?: () => void;
}

export const LibraryPane: React.FC<LibraryPaneProps> = ({
  documents,
  selectedIds,
  onToggleSelect,
  onClearSelection,
  uploading,
  scraping = false,
  uploadProgress,
  onUpload,
  onScrapeUrl,
  onDelete,
  onOpenWidgetModal,
  onClose,
}) => {
  return (
    <section
      id="workspace-docs-panel"
      className="library"
      aria-label="Session documents"
    >
      <div className="library__header">
        <div className="library__title-row">
          <div className="library__title-group">
            <h2 className="library__title">Documents</h2>
            <span className="library__count">{documents.length}</span>
          </div>
          <div className="library__header-actions">
            {onOpenWidgetModal && (
              <button
                type="button"
                className="library__widget-btn"
                onClick={onOpenWidgetModal}
                title="Embed Open-Widget on your website"
              >
                <Code2 size={13} aria-hidden="true" />
                <span>Embed Widget</span>
              </button>
            )}
            {onClose && (
              <button
                type="button"
                className="library__close-btn"
                onClick={onClose}
                title="Close documents panel"
                aria-label="Close documents panel"
              >
                <X size={16} aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
        <UploadDropzone
          onUpload={onUpload}
          uploading={uploading}
          uploadProgress={uploadProgress}
        />
        {onScrapeUrl && (
          <WebScraperBox onScrape={onScrapeUrl} scraping={scraping} />
        )}
      </div>

      {documents.length > 0 && (
        <div className="library__scope">
          <span>
            {selectedIds.length === 0
              ? "Searching all documents"
              : `${selectedIds.length} of ${documents.length} selected`}
          </span>
          {selectedIds.length > 0 && (
            <button
              type="button"
              onClick={onClearSelection}
              className="text-button"
            >
              Reset
            </button>
          )}
        </div>
      )}

      <div className="library__list">
        <DocumentList
          documents={documents}
          selectedIds={selectedIds}
          onToggleSelect={onToggleSelect}
          onDelete={onDelete}
        />
      </div>
    </section>
  );
};
