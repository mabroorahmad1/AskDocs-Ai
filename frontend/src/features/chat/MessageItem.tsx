import React, { useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Check,
  ChevronLeft,
  ChevronRight,
  Pencil,
  X,
} from "lucide-react";
import { Citation, MessageItemData } from "./askApi";
import { FormattedMessage } from "./FormattedMessage";
import { formatReferenceTitle, isRtlText } from "@/shared/lib/formatters";
import { Button } from "@/shared/ui/Button";

export interface MessageItemProps {
  message: MessageItemData;
  onCitationClick: (citation: Citation) => void;
  isLastUserMessage?: boolean;
  onEdit?: (newQuestion: string) => Promise<void>;
  onSwitchVersion?: (versionIndex: number) => void;
  onScrollToResponse?: () => void;
  onScrollToQuestion?: () => void;
}

export const MessageItem: React.FC<MessageItemProps> = ({
  message,
  onCitationClick,
  isLastUserMessage = false,
  onEdit,
  onSwitchVersion,
  onScrollToResponse,
  onScrollToQuestion,
}) => {
  const [isEditing, setIsEditing] = useState<boolean>(false);
  const [editDraft, setEditDraft] = useState<string>(message.content);
  const [submittingEdit, setSubmittingEdit] = useState<boolean>(false);
  const editTextareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    setEditDraft(message.content);
  }, [message.content]);

  useEffect(() => {
    if (isEditing && editTextareaRef.current) {
      editTextareaRef.current.focus();
      const len = editTextareaRef.current.value.length;
      editTextareaRef.current.setSelectionRange(len, len);
    }
  }, [isEditing]);

  const handleEditSubmit = async (): Promise<void> => {
    const cleaned = editDraft.trim();
    if (!cleaned || !onEdit || submittingEdit) return;
    setSubmittingEdit(true);
    setIsEditing(false);
    try {
      await onEdit(cleaned);
    } finally {
      setSubmittingEdit(false);
    }
  };

  const isUser = message.role === "user";

  if (isUser) {
    const versions = message.versions || [];
    const totalVersions =
      versions.length > 1
        ? versions.length
        : message.editCount
        ? message.editCount + 1
        : 1;
    const currentIndex =
      message.currentVersionIndex ??
      (versions.length > 0 ? versions.length - 1 : 0);
    const isQuestionRtl = isRtlText(isEditing ? editDraft : message.content);

    return (
      <div
        className="message-wrapper message-wrapper--user"
        id={`msg-${message.id}`}
      >
        <article className="message message--user" aria-label="Your question">
          {isEditing ? (
            <form
              className="message__edit-form"
              onSubmit={(e) => {
                e.preventDefault();
                void handleEditSubmit();
              }}
            >
              <textarea
                ref={editTextareaRef}
                rows={3}
                maxLength={500}
                value={editDraft}
                dir={isQuestionRtl ? "rtl" : "auto"}
                disabled={submittingEdit}
                aria-label="Edit prompt"
                onChange={(e) => setEditDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void handleEditSubmit();
                  } else if (e.key === "Escape") {
                    e.preventDefault();
                    setEditDraft(message.content);
                    setIsEditing(false);
                  }
                }}
                className="message__edit-textarea"
              />
              <div className="message__edit-footer">
                <span className="message__edit-hint">
                  {editDraft.length} / 500
                </span>
                <div className="message__edit-actions">
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    disabled={submittingEdit}
                    onClick={() => {
                      setEditDraft(message.content);
                      setIsEditing(false);
                    }}
                  >
                    <X size={13} aria-hidden="true" />
                    <span>Cancel</span>
                  </Button>
                  <Button
                    type="submit"
                    size="sm"
                    loading={submittingEdit}
                    disabled={!editDraft.trim() || submittingEdit}
                  >
                    <Check size={13} aria-hidden="true" />
                    <span>Send as new turn</span>
                  </Button>
                </div>
              </div>
            </form>
          ) : (
            <div className="message__user-row">
              <div
                className={`message__user-text${
                  isQuestionRtl ? " message__user-text--rtl" : ""
                }`}
                dir={isQuestionRtl ? "rtl" : "auto"}
              >
                {message.content}
              </div>
            </div>
          )}
        </article>

        {/* Navigation & version controls below the question */}
        <div className="question-nav-bar">
          {isLastUserMessage && onEdit && !isEditing && (
            <button
              type="button"
              className="question-nav-action-btn question-nav-action-btn--edit"
              onClick={() => {
                setEditDraft(message.content);
                setIsEditing(true);
              }}
              title="Edit prompt and send as a new message turn"
              aria-label="Edit last prompt"
            >
              <Pencil size={12} aria-hidden="true" />
              <span>Edit prompt</span>
            </button>
          )}
          {totalVersions > 1 && onSwitchVersion && (
            <div
              className="question-nav-bar__pager"
              role="group"
              aria-label="Question versions"
            >
              <button
                type="button"
                className="question-nav-btn"
                disabled={currentIndex <= 0}
                onClick={() => onSwitchVersion(currentIndex - 1)}
                title="View previous edit"
                aria-label="View previous edit"
              >
                <ChevronLeft size={13} aria-hidden="true" />
              </button>
              <span className="question-nav-bar__label">
                Version {currentIndex + 1} of {totalVersions}
              </span>
              <button
                type="button"
                className="question-nav-btn"
                disabled={currentIndex >= totalVersions - 1}
                onClick={() => onSwitchVersion(currentIndex + 1)}
                title="View next edit"
                aria-label="View next edit"
              >
                <ChevronRight size={13} aria-hidden="true" />
              </button>
            </div>
          )}

          {/* Quick buttons to toggle between previous question & response and new edit */}
          {totalVersions > 1 && onSwitchVersion && (
            <>
              {currentIndex < totalVersions - 1 ? (
                <button
                  type="button"
                  className="question-nav-action-btn"
                  onClick={() => {
                    onSwitchVersion(totalVersions - 1);
                    onScrollToResponse?.();
                  }}
                  title="Jump to new edit and response"
                >
                  <span>View new edit &amp; response &rarr;</span>
                </button>
              ) : (
                <button
                  type="button"
                  className="question-nav-action-btn"
                  onClick={() => {
                    onSwitchVersion(currentIndex - 1);
                    onScrollToResponse?.();
                  }}
                  title="View previous question & response"
                >
                  <span>&larr; View previous question &amp; response</span>
                </button>
              )}
            </>
          )}

          {onScrollToResponse && (
            <button
              type="button"
              className="question-nav-action-btn question-nav-action-btn--scroll"
              onClick={onScrollToResponse}
              title="Scroll down to response"
            >
              <ArrowDown size={12} aria-hidden="true" />
              <span>Scroll to response</span>
            </button>
          )}
        </div>
      </div>
    );
  }

  const isAnswerRtl = isRtlText(message.content);

  return (
    <article
      className="message message--assistant"
      aria-label="Answer"
      id={`msg-${message.id}`}
    >
      <div className="message__header">
        <div className="message__label">Answer</div>
        {onScrollToQuestion && (
          <button
            type="button"
            className="message__jump-question-btn"
            onClick={onScrollToQuestion}
            title="Scroll to question"
            aria-label="Scroll to question"
          >
            <ArrowUp size={12} aria-hidden="true" />
            <span>To question</span>
          </button>
        )}
      </div>

      <div
        dir={isAnswerRtl ? "rtl" : "auto"}
        className={`message__body${
          !message.answerable ? " message__body--muted" : ""
        }${isAnswerRtl ? " message__body--rtl" : ""}`}
      >
        <FormattedMessage
          content={message.content}
          citations={message.citations}
          onCitationClick={onCitationClick}
        />
      </div>

      {message.citations.length > 0 && (
        <ul className="source-list" aria-label="Cited sources">
          {message.citations.map((cit) => (
            <li key={`${cit.chunk_id}-${cit.number}`} className="source-list__item">
              <button
                type="button"
                onClick={() => onCitationClick(cit)}
                title={cit.document_title}
                className="source-card"
              >
                <span className="source-card__number">{cit.number}</span>
                <span className="source-card__title">
                  {formatReferenceTitle(cit.document_title)}
                </span>
                <span className="source-card__page">
                  p. {cit.page_start}
                  {cit.page_end > cit.page_start ? `–${cit.page_end}` : ""}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </article>
  );
};
