import React, { useEffect, useRef, useState } from "react";
import { AlertCircle, Globe, Upload, X } from "lucide-react";
import { UploadDropzone } from "./UploadDropzone";
import { WebScraperBox } from "./WebScraperBox";

export interface AddSourceDialogProps {
  open: boolean;
  onClose: () => void;
  uploading: boolean;
  scraping: boolean;
  uploadProgress?: number;
  error?: string | null;
  onUpload: (file: File) => Promise<void>;
  onScrapeUrl: (url: string) => Promise<void>;
}

type SourceTab = "file" | "url";

const FOCUSABLE_SELECTOR =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export const AddSourceDialog: React.FC<AddSourceDialogProps> = ({
  open,
  onClose,
  uploading,
  scraping,
  uploadProgress,
  error,
  onUpload,
  onScrapeUrl,
}) => {
  const [activeTab, setActiveTab] = useState<SourceTab>("file");
  const panelRef = useRef<HTMLDivElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const busy = uploading || scraping;

  useEffect(() => {
    if (!open) return;

    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const panel = panelRef.current;
    if (panel) {
      const firstFocusable = panel.querySelector<HTMLElement>(FOCUSABLE_SELECTOR);
      firstFocusable?.focus();
    }

    const handleKeyDown = (e: KeyboardEvent): void => {
      if (e.key === "Escape" && !busy) {
        onClose();
        return;
      }
      if (e.key === "Tab" && panelRef.current) {
        const focusables = Array.from(
          panelRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)
        );
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      previousFocusRef.current?.focus();
    };
  }, [open, busy, onClose]);

  if (!open) return null;

  const handleFileUpload = async (file: File): Promise<void> => {
    await onUpload(file);
    onClose();
  };

  const handleUrlScrape = async (url: string): Promise<void> => {
    await onScrapeUrl(url);
    onClose();
  };

  return (
    <div className="add-source-modal">
      <div
        className="add-source-modal__backdrop"
        onClick={() => {
          if (!busy) onClose();
        }}
        aria-hidden="true"
      />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="add-source-dialog-title"
        className="add-source-modal__panel"
      >
        <header className="add-source-modal__header">
          <h2 id="add-source-dialog-title" className="add-source-modal__title">
            Add to session
          </h2>
          <button
            type="button"
            onClick={onClose}
            disabled={busy}
            aria-label="Close add source dialog"
            className="icon-button"
          >
            <X size={16} aria-hidden="true" />
          </button>
        </header>

        <div
          className="add-source-modal__tabs"
          role="tablist"
          aria-label="Source type"
        >
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "file"}
            disabled={busy}
            onClick={() => setActiveTab("file")}
            className={`add-source-modal__tab ${
              activeTab === "file" ? "add-source-modal__tab--active" : ""
            }`}
          >
            <Upload size={14} aria-hidden="true" />
            <span>Upload file</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "url"}
            disabled={busy}
            onClick={() => setActiveTab("url")}
            className={`add-source-modal__tab ${
              activeTab === "url" ? "add-source-modal__tab--active" : ""
            }`}
          >
            <Globe size={14} aria-hidden="true" />
            <span>Add web link</span>
          </button>
        </div>

        <div className="add-source-modal__body" role="tabpanel">
          {error && (
            <div className="alert alert--danger add-source-modal__error" role="alert">
              <AlertCircle size={15} aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {activeTab === "file" ? (
            <UploadDropzone
              onUpload={handleFileUpload}
              uploading={uploading}
              uploadProgress={uploadProgress}
            />
          ) : (
            <WebScraperBox onScrape={handleUrlScrape} scraping={scraping} />
          )}
        </div>
      </div>
    </div>
  );
};
