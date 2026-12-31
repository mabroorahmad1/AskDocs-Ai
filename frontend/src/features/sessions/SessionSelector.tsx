import React, { useState } from "react";
import {
  Activity,
  MessageSquare,
  PanelLeft,
  PanelLeftClose,
  Pin,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import { User } from "@/features/auth";
import { Button } from "@/shared/ui/Button";
import { Session } from "./sessionsApi";

export interface SessionSelectorProps {
  sessions: Session[];
  activeSession: Session | null;
  currentUser: User;
  collapsed?: boolean;
  onExpand?: () => void;
  onToggleCollapse?: () => void;
  onSelect: (session: Session | null) => void;
  onCreate: (title: string) => Promise<Session>;
  onDeleteSession?: (session: Session) => void;
  onOpenUsage: () => void;
  onOpenProfile: () => void;
  onClose?: () => void;
}

export const SessionSelector: React.FC<SessionSelectorProps> = ({
  sessions,
  activeSession,
  currentUser,
  collapsed = false,
  onExpand,
  onToggleCollapse,
  onSelect,
  onCreate,
  onDeleteSession,
  onOpenUsage,
  onOpenProfile,
  onClose,
}) => {
  const [creating, setCreating] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleCreateSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    const trimmed = newTitle.trim();
    if (!trimmed || submitting) return;
    setSubmitting(true);
    try {
      await onCreate(trimmed);
      setNewTitle("");
      setCreating(false);
    } finally {
      setSubmitting(false);
    }
  };

  const getUserInitials = (): string => {
    const source = (currentUser.display_name || currentUser.email || "U").trim();
    const parts = source.split(/\s+/).filter(Boolean);
    if (parts.length >= 2) {
      return `${parts[0].charAt(0)}${parts[1].charAt(0)}`.toUpperCase();
    }
    return source.slice(0, 2).toUpperCase();
  };

  const userInitial = getUserInitials();
  const roleLabel = currentUser.role
    ? currentUser.role.charAt(0).toUpperCase() + currentUser.role.slice(1)
    : currentUser.email;

  return (
    <aside className="sidebar" aria-label="Sessions and account">
      <div className="sidebar__header">
        <button
          type="button"
          className="sidebar__brand-btn"
          onClick={() => onSelect(null)}
          title="Go to Default Screen"
          aria-label="AskDocs Home - Go to Default Screen"
        >
          <img
            src="/logo-mark.png"
            alt=""
            className="brand-mark-img"
            aria-hidden="true"
          />
          <span className="brand-name">AskDocs</span>
        </button>
        {onToggleCollapse && (
          <button
            type="button"
            className="sidebar__collapse-btn"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <PanelLeft size={17} aria-hidden="true" />
            ) : (
              <PanelLeftClose size={17} aria-hidden="true" />
            )}
          </button>
        )}
        {onClose && (
          <button
            type="button"
            className="sidebar__close-btn"
            onClick={onClose}
            aria-label="Close sidebar"
            title="Close sidebar"
          >
            <X size={18} aria-hidden="true" />
          </button>
        )}
      </div>

      <div className="sidebar__new">
        {creating && !collapsed ? (
          <form onSubmit={handleCreateSubmit} className="sidebar__new-form">
            <input
              type="text"
              placeholder="Session title"
              aria-label="Session title"
              autoFocus
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              className="input input--sm"
            />
            <div className="sidebar__new-actions">
              <Button size="sm" type="submit" loading={submitting}>
                Create
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setCreating(false);
                  setNewTitle("");
                }}
              >
                Cancel
              </Button>
            </div>
          </form>
        ) : (
          <Button
            variant="secondary"
            block={!collapsed}
            onClick={() => {
              if (collapsed && onExpand) {
                onExpand();
              }
              setCreating(true);
            }}
            title="New session"
            aria-label="New session"
            className="sidebar__new-btn"
          >
            <Plus size={15} aria-hidden="true" />
            <span className="sidebar__btn-label">New session</span>
          </Button>
        )}
      </div>

      <div className="sidebar__group-label">Sessions</div>

      <ul className="session-list" role="list">
        {sessions.map((session) => {
          const isCurrent = activeSession?.id === session.id;
          return (
            <li key={session.id} className="session-item-row">
              <button
                type="button"
                onClick={() => onSelect(session)}
                aria-current={isCurrent ? "true" : undefined}
                className="session-item"
              >
                {session.is_pinned ? (
                  <Pin
                    size={14}
                    className="session-item__icon session-item__pin-icon"
                    aria-label="Pinned session"
                  />
                ) : (
                  <MessageSquare
                    size={14}
                    className="session-item__icon"
                    aria-hidden="true"
                  />
                )}
                <span className="session-item__title">{session.title}</span>
              </button>
              {onDeleteSession && (
                <button
                  type="button"
                  className="session-item__delete-btn"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteSession(session);
                  }}
                  title={`Delete session "${session.title}"`}
                  aria-label={`Delete session "${session.title}"`}
                >
                  <Trash2 size={13} aria-hidden="true" />
                </button>
              )}
            </li>
          );
        })}
      </ul>

      <div className="sidebar__footer">
        <button
          type="button"
          onClick={onOpenUsage}
          title="Usage and limits"
          aria-label="Usage and limits"
          className="sidebar__nav-button"
        >
          <Activity size={16} aria-hidden="true" />
          <span className="sidebar__btn-label">Usage and limits</span>
        </button>

        <button
          type="button"
          className="account account--clickable"
          onClick={onOpenProfile}
          title="Open Profile & Account"
          aria-label="Open Profile & Account"
        >
          <span className="account__avatar" aria-hidden="true">
            {userInitial}
          </span>
          <div className="account__text">
            <div className="account__name">
              {currentUser.display_name || currentUser.email}
            </div>
            <div className="account__email">{roleLabel}</div>
          </div>
        </button>
      </div>
    </aside>
  );
};
