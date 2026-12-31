import React, { useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowUp, MessageSquare, Minimize2, X } from "lucide-react";
import { getApiUrl } from "@/shared/lib/apiClient";
import { FormattedMessage } from "@/features/chat/FormattedMessage";

export interface AskDocsOpenWidgetProps {
  widgetToken: string;
  title?: string;
  onClosePreview?: () => void;
}

interface WidgetMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
}

interface WidgetAskResponse {
  answerable: boolean;
  answer: string;
}

const DEFAULT_GREETING_MESSAGE = "Hi! How can I help you today?";

const GREETING_REGEX =
  /^\s*(?:hi|hello|hey|hi there|hello there|hey there|greetings|good\s+(?:morning|afternoon|evening)|howdy)[\s!.?]*$/i;

const PREAMBLE_REGEX =
  /^\s*(?:based on|according to)\s+(?:the\s+)?(?:provided\s+|uploaded\s+|session\s+)?(?:documents?|passages?|text|context|sources?|information)\s*[,:-]\s*/i;

function formatWidgetContent(raw: string): string {
  let cleaned = raw.trim();

  // Strip trailing citation lists or references section
  cleaned = cleaned.replace(
    /(?:\n+\s*(?:###?\s*(?:References?|Sources?)|(?:\*\*)?(?:References?|Sources?)(?:\*\*)?:?)\s*)?(?:\n+\s*\[\d+\][^\n]+)+$/i,
    ""
  );

  cleaned = cleaned.replace(PREAMBLE_REGEX, "");
  if (cleaned.length > 0 && /^[a-z]/.test(cleaned)) {
    cleaned = cleaned.charAt(0).toUpperCase() + cleaned.slice(1);
  }

  cleaned = cleaned
    .replace(/\s*\[\d+\]/g, "")
    .replace(/\s+([.,;:!?])/g, "$1")
    .replace(/(?<!\n)\s*(#{1,6}\s+)/g, "\n\n$1")
    .replace(/(#{1,6})\s+\*\*([^*]+)\*\*\s*\*\s+/g, "$1 $2\n\n- ")
    .replace(/(#{1,6})\s+\*\*([^*]+)\*\*\s+(?=\S)/g, "$1 $2\n\n")
    .replace(/^(#{1,6})\s+\*\*([^*]+)\*\*\s*$/gm, "$1 $2")
    .replace(/(?<=[.!?:])\s+[*-]\s+(?=\*\*|[A-Z])/g, "\n- ")
    .replace(/\s+\*\s+(\*\*[^*]+\*\*)/g, "\n- $1")
    .replace(/^\*\s+/gm, "- ")
    .replace(/\n{3,}/g, "\n\n");

  return cleaned.trim();
}

export const AskDocsOpenWidget: React.FC<AskDocsOpenWidgetProps> = ({
  widgetToken,
  title = "AskDocs Knowledge Assistant",
  onClosePreview,
}) => {
  const [open, setOpen] = useState<boolean>(true);
  const [query, setQuery] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [isScrolledAbove, setIsScrolledAbove] = useState<boolean>(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const [messages, setMessages] = useState<WidgetMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content: DEFAULT_GREETING_MESSAGE,
    },
  ]);

  useEffect(() => {
    setOpen(true);
    setQuery("");
    setIsScrolledAbove(false);
    setMessages([
      {
        id: "welcome",
        role: "assistant",
        content: DEFAULT_GREETING_MESSAGE,
      },
    ]);
  }, [widgetToken]);

  const handleScroll = (): void => {
    if (!scrollRef.current) return;
    const { scrollTop, scrollHeight, clientHeight } = scrollRef.current;
    const scrolledUp = scrollHeight - scrollTop - clientHeight > 48;
    setIsScrolledAbove(scrolledUp);
  };

  const handleJumpToBottom = (): void => {
    if (!scrollRef.current) return;
    scrollRef.current.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  };

  useEffect(() => {
    if (scrollRef.current && !isScrolledAbove) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, loading, isScrolledAbove]);

  const handleSend = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed || loading) return;

    const userMsg: WidgetMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setQuery("");

    if (GREETING_REGEX.test(trimmed)) {
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: DEFAULT_GREETING_MESSAGE,
        },
      ]);
      return;
    }

    setLoading(true);

    try {
      const endpoint = getApiUrl("/api/v1/widget/ask");
      const res = await fetch(endpoint, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
        },
        body: JSON.stringify({
          widget_token: widgetToken,
          question: trimmed,
        }),
      });

      if (!res.ok) {
        const errorData = (await res.json().catch(() => ({}))) as {
          message?: string;
          detail?: string | Array<{ msg?: string }>;
        };
        const detailMsg = Array.isArray(errorData.detail)
          ? errorData.detail[0]?.msg
          : typeof errorData.detail === "string"
            ? errorData.detail
            : undefined;
        throw new Error(
          errorData.message || detailMsg || `Server responded with status ${res.status}`
        );
      }

      const data = (await res.json()) as WidgetAskResponse;
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: formatWidgetContent(data.answer),
        },
      ]);
    } catch (err: unknown) {
      const msg =
        err instanceof Error
          ? err.message === "Failed to fetch"
            ? "Unable to connect to the backend server. The service may be waking up or deploying, please try again in a few seconds."
            : err.message
          : "Unable to reach knowledge assistant.";
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          content: msg,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="open-widget-root" aria-label="Embedded Knowledge Assistant">
      {open ? (
        <div className="open-widget-panel">
          <header className="open-widget-header">
            <div className="open-widget-header__brand">
              <span className="open-widget-header__badge">
                <MessageSquare size={13} aria-hidden="true" />
              </span>
              <div>
                <h3 className="open-widget-header__title">{title}</h3>
                <span className="open-widget-header__subtitle">
                  Verified Organization Knowledge Base
                </span>
              </div>
            </div>
            <div className="open-widget-header__actions">
              <button
                type="button"
                className="open-widget-icon-btn"
                onClick={() => setOpen(false)}
                title="Minimize widget"
                aria-label="Minimize widget"
              >
                <Minimize2 size={14} aria-hidden="true" />
              </button>
              {onClosePreview && (
                <button
                  type="button"
                  className="open-widget-icon-btn"
                  onClick={onClosePreview}
                  title="Close preview"
                  aria-label="Close preview"
                >
                  <X size={15} aria-hidden="true" />
                </button>
              )}
            </div>
          </header>

          <div
            ref={scrollRef}
            className="open-widget-messages"
            onScroll={handleScroll}
          >
            {messages.map((m) => (
              <div
                key={m.id}
                className={`open-widget-msg open-widget-msg--${m.role}`}
              >
                {m.role === "assistant" ? (
                  <div className="open-widget-msg__markdown">
                    <FormattedMessage
                      content={m.content}
                      citations={[]}
                      onCitationClick={() => {}}
                    />
                  </div>
                ) : (
                  <div className="open-widget-msg__text">{m.content}</div>
                )}
              </div>
            ))}
            {loading && (
              <div className="open-widget-msg open-widget-msg--assistant">
                <span className="open-widget-typing">Searching verified sources...</span>
              </div>
            )}
          </div>

          <div className="open-widget-composer-wrap">
            {isScrolledAbove && (
              <button
                type="button"
                className="open-widget-jump-btn"
                onClick={handleJumpToBottom}
                title="Jump to bottom"
                aria-label="Jump to bottom"
              >
                <ArrowDown size={14} aria-hidden="true" />
              </button>
            )}
            <form className="open-widget-composer" onSubmit={(e) => void handleSend(e)}>
              <input
                type="text"
                maxLength={500}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                disabled={loading}
                placeholder="Ask a question about our documents..."
                aria-label="Ask a question"
                className="open-widget-composer__input"
              />
              <button
                type="submit"
                disabled={!query.trim() || loading}
                className="open-widget-composer__send"
                aria-label="Send question"
              >
                <ArrowUp size={15} aria-hidden="true" />
              </button>
            </form>
          </div>
        </div>
      ) : (
        <button
          type="button"
          className="open-widget-launcher"
          onClick={() => setOpen(true)}
          aria-label="Open Knowledge Assistant"
        >
          <MessageSquare size={18} aria-hidden="true" />
          <span>AskDocs</span>
        </button>
      )}
    </div>
  );
};
