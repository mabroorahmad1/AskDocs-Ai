import React, { useState } from "react";
import { ArrowUp, FileStack, Plus } from "lucide-react";
import { Button } from "@/shared/ui/Button";
import { isRtlText } from "@/shared/lib/formatters";

export interface ComposerProps {
  onSend: (text: string) => Promise<void>;
  onOpenAddSource?: () => void;
  loading: boolean;
  disabled?: boolean;
  selectedCount?: number;
  totalDocsCount?: number;
}

export const Composer: React.FC<ComposerProps> = ({
  onSend,
  onOpenAddSource,
  loading,
  disabled = false,
  selectedCount = 0,
  totalDocsCount = 0,
}) => {
  const [text, setText] = useState("");
  const maxLength = 500;

  const handleKeyDown = (
    e: React.KeyboardEvent<HTMLTextAreaElement>
  ): void => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSubmit();
    }
  };

  const handleSubmit = async (): Promise<void> => {
    const query = text.trim();
    if (!query || loading || disabled) return;
    setText("");
    await onSend(query);
  };

  const scopeLabel =
    totalDocsCount === 0
      ? "Upload a document to start"
      : selectedCount > 0
      ? `Searching ${selectedCount} selected ${
          selectedCount === 1 ? "document" : "documents"
        }`
      : `Searching all ${totalDocsCount} ${
          totalDocsCount === 1 ? "document" : "documents"
        }`;

  const isRtl = isRtlText(text);

  return (
    <div className="composer">
      <div className="composer__box">
        <textarea
          rows={2}
          value={text}
          dir={isRtl ? "rtl" : "auto"}
          disabled={disabled || loading}
          maxLength={maxLength}
          placeholder={
            disabled
              ? "Select or create a session to begin"
              : "Ask a question about your session documents..."
          }
          aria-label="Ask a question"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          className={`composer__input${isRtl ? " composer__input--rtl" : ""}`}
        />

        <div className="composer__footer">
          <div className="composer__start">
            {onOpenAddSource && (
              <button
                type="button"
                onClick={onOpenAddSource}
                disabled={disabled}
                className="composer__add-btn"
                title="Upload document or add URL"
                aria-label="Upload document or add URL"
              >
                <Plus size={16} aria-hidden="true" />
              </button>
            )}
            <span className="composer__scope">
              <FileStack size={13} aria-hidden="true" />
              <span>{scopeLabel}</span>
            </span>
          </div>

          <div className="composer__end">
            <span
              className="composer__counter"
              data-near-limit={text.length > 450 ? "true" : undefined}
            >
              {text.length} / {maxLength}
            </span>

            <Button
              size="sm"
              onClick={handleSubmit}
              disabled={!text.trim() || disabled || loading}
              loading={loading}
              aria-label="Send question"
              className="composer__send"
            >
              {!loading && <ArrowUp size={15} aria-hidden="true" />}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};
