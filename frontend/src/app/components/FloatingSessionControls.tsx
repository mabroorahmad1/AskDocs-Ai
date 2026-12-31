import React, { useEffect, useRef, useState } from "react";
import {
  Code2,
  Files,
  MoreVertical,
  Pencil,
  Pin,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { Session } from "@/features/sessions";

export interface FloatingSessionControlsProps {
  activeSession: Session;
  docsOpen: boolean;
  documentsCount: number;
  onToggleDocs: () => void;
  pinnedCount: number;
  onTogglePinSession: (sessionId: string) => Promise<Session>;
  onOpenRename: () => void;
  onOpenDelete: () => void;
  onOpenEmbedWidget: () => void;
  chatSearchQuery: string;
  onSearchQueryChange: (query: string) => void;
}

export const FloatingSessionControls: React.FC<FloatingSessionControlsProps> = ({
  activeSession,
  docsOpen,
  documentsCount,
  onToggleDocs,
  pinnedCount,
  onTogglePinSession,
  onOpenRename,
  onOpenDelete,
  onOpenEmbedWidget,
  chatSearchQuery,
  onSearchQueryChange,
}) => {
  const [menuOpen, setMenuOpen] = useState<boolean>(false);
  const [searchOpen, setSearchOpen] = useState<boolean>(false);
  const [pinLoading, setPinLoading] = useState<boolean>(false);
  const [pinFeedback, setPinFeedback] = useState<string>("");
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setMenuOpen(false);
    setSearchOpen(false);
    setPinFeedback("");
  }, [activeSession.id]);

  useEffect(() => {
    if (!menuOpen && !searchOpen) return;
    const handleOutside = (e: MouseEvent): void => {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        setMenuOpen(false);
        if (!chatSearchQuery) {
          setSearchOpen(false);
        }
      }
    };
    const handleKey = (e: KeyboardEvent): void => {
      if (e.key === "Escape") {
        setMenuOpen(false);
        setSearchOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    window.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      window.removeEventListener("keydown", handleKey);
    };
  }, [menuOpen, searchOpen, chatSearchQuery]);

  const handleTogglePin = async (): Promise<void> => {
    if (pinLoading) return;
    const isCurrentlyPinned = Boolean(activeSession.is_pinned);
    if (!isCurrentlyPinned && pinnedCount >= 3) {
      setPinFeedback("Up to 3 sessions can be pinned");
      setMenuOpen(false);
      setTimeout(() => setPinFeedback(""), 3000);
      return;
    }
    setPinLoading(true);
    setPinFeedback("");
    try {
      await onTogglePinSession(activeSession.id);
      setMenuOpen(false);
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message
          ? err.message
          : "Up to 3 sessions can be pinned";
      setPinFeedback(msg);
      setTimeout(() => setPinFeedback(""), 3500);
    } finally {
      setPinLoading(false);
    }
  };

  const isPinned = Boolean(activeSession.is_pinned);

  return (
    <div className="floating-controls" ref={containerRef}>
      {pinFeedback && (
        <span className="floating-controls__feedback" role="status">
          {pinFeedback}
        </span>
      )}

      <div className="floating-controls__bar">
        <button
          type="button"
          onClick={onToggleDocs}
          aria-expanded={docsOpen}
          aria-controls="workspace-docs-panel"
          title={docsOpen ? "Hide documents panel" : "Open documents panel"}
          aria-label={docsOpen ? "Hide documents panel" : "Open documents panel"}
          className={`floating-controls__docs-btn ${
            docsOpen ? "floating-controls__docs-btn--active" : ""
          }`}
        >
          <Files size={15} aria-hidden="true" />
          <span>Docs</span>
          {documentsCount > 0 && (
            <span className="floating-controls__badge">{documentsCount}</span>
          )}
        </button>

        <button
          type="button"
          onClick={() => {
            setMenuOpen((prev) => !prev);
            setSearchOpen(false);
          }}
          aria-haspopup="menu"
          aria-expanded={menuOpen}
          title="Chat options"
          aria-label="Chat options"
          className={`floating-controls__more-btn ${
            menuOpen ? "floating-controls__more-btn--active" : ""
          }`}
        >
          <MoreVertical size={16} aria-hidden="true" />
          {chatSearchQuery && (
            <span className="search-active-dot" aria-hidden="true" />
          )}
        </button>
      </div>

      {menuOpen && (
        <div
          className="floating-menu"
          role="menu"
          aria-label="Session actions"
        >
          <button
            type="button"
            role="menuitem"
            disabled={pinLoading}
            onClick={() => void handleTogglePin()}
            className="floating-menu__item"
          >
            <Pin
              size={14}
              aria-hidden="true"
              className={isPinned ? "floating-menu__pin--active" : undefined}
            />
            <span>{isPinned ? "Unpin chat" : "Pin chat"}</span>
          </button>

          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setMenuOpen(false);
              onOpenRename();
            }}
            className="floating-menu__item"
          >
            <Pencil size={14} aria-hidden="true" />
            <span>Rename chat</span>
          </button>

          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setMenuOpen(false);
              setSearchOpen(true);
            }}
            className="floating-menu__item"
          >
            <Search size={14} aria-hidden="true" />
            <span>Search in chat</span>
          </button>

          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setMenuOpen(false);
              onOpenEmbedWidget();
            }}
            className="floating-menu__item"
          >
            <Code2 size={14} aria-hidden="true" />
            <span>Embed widget</span>
          </button>

          <div className="floating-menu__divider" role="separator" />

          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setMenuOpen(false);
              onOpenDelete();
            }}
            className="floating-menu__item floating-menu__item--danger"
          >
            <Trash2 size={14} aria-hidden="true" />
            <span>Delete chat</span>
          </button>
        </div>
      )}

      {searchOpen && (
        <div
          className="floating-search-popover floating-search-popover--inline"
          role="dialog"
          aria-label="Search chat"
        >
          <Search
            size={14}
            className="floating-search-popover__icon"
            aria-hidden="true"
          />
          <input
            type="text"
            autoFocus
            placeholder="Search in chat..."
            aria-label="Search chat messages"
            value={chatSearchQuery}
            onChange={(e) => onSearchQueryChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                setSearchOpen(false);
              }
            }}
            className="floating-search-popover__input"
          />
          {chatSearchQuery && (
            <button
              type="button"
              className="floating-search-popover__clear"
              onClick={() => onSearchQueryChange("")}
              title="Clear search"
              aria-label="Clear search"
            >
              <X size={12} aria-hidden="true" />
            </button>
          )}
          <button
            type="button"
            className="floating-search-popover__close"
            onClick={() => setSearchOpen(false)}
            title="Close search"
            aria-label="Close search"
          >
            <X size={14} aria-hidden="true" />
          </button>
        </div>
      )}
    </div>
  );
};
