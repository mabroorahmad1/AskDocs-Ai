import React, { useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowUpRight } from "lucide-react";
import { Citation, MessageItemData } from "./askApi";
import { MessageItem } from "./MessageItem";
import { Composer } from "./Composer";

export interface ChatPaneProps {
  messages: MessageItemData[];
  loading: boolean;
  statusText: string;
  onSend: (text: string) => Promise<void>;
  onOpenAddSource?: () => void;
  onEditLastQuestion?: (newQuestion: string) => Promise<void>;
  onSwitchQuestionVersion?: (userMsgId: string, versionIndex: number) => void;
  onCitationClick: (citation: Citation) => void;
  disabled?: boolean;
  selectedCount?: number;
  totalDocsCount?: number;
  searchQuery?: string;
  onClearSearch?: () => void;
  topRightControls?: React.ReactNode;
}

const STARTER_PROMPTS: ReadonlyArray<{ title: string; label: string }> = [
  {
    title: "Summarize the key findings and main conclusions",
    label: "Executive summary",
  },
  {
    title: "What are the primary risks, constraints, or obligations?",
    label: "Risk & policy check",
  },
  {
    title: "Extract important dates, metrics, and action items",
    label: "Key facts & numbers",
  },
];

export const ChatPane: React.FC<ChatPaneProps> = ({
  messages,
  loading,
  statusText,
  onSend,
  onOpenAddSource,
  onEditLastQuestion,
  onSwitchQuestionVersion,
  onCitationClick,
  disabled = false,
  selectedCount = 0,
  totalDocsCount = 0,
  searchQuery = "",
  onClearSearch,
  topRightControls,
}) => {
  const scrollRef = useRef<HTMLDivElement>(null);
  const shouldForceScrollRef = useRef<boolean>(false);
  const [isScrolledAbove, setIsScrolledAbove] = useState<boolean>(false);

  const lastUserMsgIndex = messages.map((m) => m.role).lastIndexOf("user");

  const scrollToElement = (targetId: string): void => {
    const el = document.getElementById(`msg-${targetId}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  const q = searchQuery.trim().toLowerCase();
  const filteredMessages = q
    ? messages.filter((m) => m.content.toLowerCase().includes(q))
    : messages;

  const handleScroll = (): void => {
    if (!scrollRef.current) return;
    const { scrollTop, scrollHeight, clientHeight } = scrollRef.current;
    const scrolledUp = scrollHeight - scrollTop - clientHeight > 80;
    setIsScrolledAbove(scrolledUp);
  };

  const handleUserManualScroll = (e: React.WheelEvent<HTMLDivElement>): void => {
    if (e.deltaY < 0) {
      shouldForceScrollRef.current = false;
    }
  };

  const handleJumpToBottom = (): void => {
    if (!scrollRef.current) return;
    shouldForceScrollRef.current = false;
    scrollRef.current.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  };

  const handleSendAndScroll = async (text: string): Promise<void> => {
    shouldForceScrollRef.current = true;
    setIsScrolledAbove(false);
    requestAnimationFrame(() => {
      if (scrollRef.current) {
        scrollRef.current.scrollTo({
          top: scrollRef.current.scrollHeight,
          behavior: "smooth",
        });
      }
    });
    await onSend(text);
  };

  const handleEditAndScroll = async (newText: string): Promise<void> => {
    if (!onEditLastQuestion) return;
    shouldForceScrollRef.current = true;
    setIsScrolledAbove(false);
    requestAnimationFrame(() => {
      if (scrollRef.current) {
        scrollRef.current.scrollTo({
          top: scrollRef.current.scrollHeight,
          behavior: "smooth",
        });
      }
    });
    await onEditLastQuestion(newText);
  };

  useEffect(() => {
    if (!scrollRef.current) return;
    if (shouldForceScrollRef.current || !isScrolledAbove) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
    if (!loading) {
      shouldForceScrollRef.current = false;
    }
  }, [messages, loading, isScrolledAbove]);

  const canRunStarter = !disabled && !loading && totalDocsCount > 0;

  return (
    <section className="chat" aria-label="Conversation">
      {topRightControls}
      <div
        ref={scrollRef}
        className="chat__scroll"
        onScroll={handleScroll}
        onWheel={handleUserManualScroll}
      >
        {q && (
          <div className="chat__search-banner" role="status">
            <span>
              Matching <strong>{filteredMessages.length}</strong> of {messages.length} messages for &ldquo;{searchQuery}&rdquo;
            </span>
            {onClearSearch && (
              <button
                type="button"
                onClick={onClearSearch}
                className="chat__search-banner-clear"
              >
                Clear filter
              </button>
            )}
          </div>
        )}

        {messages.length === 0 && !loading ? (
          <div className="chat__empty">
            <h2 className="chat__empty-title">Ask your session documents</h2>
            <p className="chat__empty-text">
              Add PDF, DOCX, TXT, Markdown files, or web links using + or Docs
              to ask questions with exact source citations.
            </p>

            <div className="starter-grid" role="group" aria-label="Suggested questions">
              {STARTER_PROMPTS.map((item) => (
                <button
                  key={item.title}
                  type="button"
                  disabled={!canRunStarter}
                  onClick={() => void handleSendAndScroll(item.title)}
                  title={
                    totalDocsCount === 0
                      ? "Upload a document first to run this question"
                      : `Ask: ${item.title}`
                  }
                  className="starter-card"
                >
                  <span className="starter-card__title">{item.title}</span>
                  <span className="starter-card__meta">
                    <span>{item.label}</span>
                    <ArrowUpRight size={13} aria-hidden="true" />
                  </span>
                </button>
              ))}
            </div>
          </div>
        ) : filteredMessages.length === 0 && q ? (
          <div className="chat__empty">
            <h2 className="chat__empty-title">No matching messages</h2>
            <p className="chat__empty-text">
              No prompt or response in this session matches &ldquo;{searchQuery}&rdquo;.
            </p>
            {onClearSearch && (
              <button
                type="button"
                className="btn btn--secondary btn--sm"
                onClick={onClearSearch}
              >
                Show all messages
              </button>
            )}
          </div>
        ) : (
          <div className="chat__thread">
            {filteredMessages.map((msg) => {
              const isUser = msg.role === "user";
              const origIndex = messages.findIndex((m) => m.id === msg.id);
              const isLastUser = isUser && origIndex === lastUserMsgIndex;

              const pairedAssistant = isUser
                ? messages.find(
                    (m, i) => i > origIndex && m.role === "assistant"
                  )
                : null;
              const pairedUser = !isUser
                ? [...messages.slice(0, origIndex)]
                    .reverse()
                    .find((m) => m.role === "user")
                : null;

              return (
                <MessageItem
                  key={msg.id}
                  message={msg}
                  onCitationClick={onCitationClick}
                  isLastUserMessage={isLastUser}
                  onEdit={
                    isLastUser && onEditLastQuestion
                      ? (newText) => handleEditAndScroll(newText)
                      : undefined
                  }
                  onSwitchVersion={
                    onSwitchQuestionVersion
                      ? (vIdx) => onSwitchQuestionVersion(msg.id, vIdx)
                      : undefined
                  }
                  onScrollToResponse={
                    pairedAssistant
                      ? () => scrollToElement(pairedAssistant.id)
                      : undefined
                  }
                  onScrollToQuestion={
                    pairedUser
                      ? () => scrollToElement(pairedUser.id)
                      : undefined
                  }
                />
              );
            })}

            {loading && (
              <div className="message__pending" role="status" aria-live="polite">
                <span>{statusText || "Searching session passages..."}</span>
                <div className="progress-line" aria-hidden="true">
                  <div className="progress-line__bar" />
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="chat__composer-container">
        {isScrolledAbove && (
          <button
            type="button"
            className="jump-to-bottom-btn"
            onClick={handleJumpToBottom}
            title="Jump to latest message"
            aria-label="Jump to latest message"
          >
            <ArrowDown size={14} aria-hidden="true" />
            <span>Jump to bottom</span>
          </button>
        )}

        <Composer
          onSend={handleSendAndScroll}
          onOpenAddSource={onOpenAddSource}
          loading={loading}
          disabled={disabled}
          selectedCount={selectedCount}
          totalDocsCount={totalDocsCount}
        />
      </div>
    </section>
  );
};
