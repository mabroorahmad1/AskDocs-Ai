import React from "react";
import { Plus } from "lucide-react";
import { Session } from "@/features/sessions";
import { Button } from "@/shared/ui/Button";

export interface DefaultScreenProps {
  displayedDescription: string;
  sessions: Session[];
  onOpenCreateDialog: () => void;
  onSelectSession: (session: Session) => void;
}

export const DefaultScreen: React.FC<DefaultScreenProps> = ({
  displayedDescription,
  sessions,
  onOpenCreateDialog,
  onSelectSession,
}) => {
  return (
    <main className="default-screen">
      <div className="default-screen__wrapper">
        <div className="default-screen__header">
          <h1 className="default-screen__title">
            Create a new session to get started
          </h1>

          <p className="default-screen__desc" aria-live="polite">
            <span>{displayedDescription}</span>
            <span className="typewriter-cursor" aria-hidden="true">
              |
            </span>
          </p>
        </div>

        <div className="default-screen__action">
          <Button
            type="button"
            size="md"
            variant="primary"
            onClick={onOpenCreateDialog}
            className="default-screen__create-btn"
          >
            <Plus size={18} aria-hidden="true" />
            <span>Create session</span>
          </Button>
        </div>

        {sessions.length > 0 && (
          <div className="default-screen__recent">
            <h2 className="default-screen__recent-label">
              Or resume an active session
            </h2>
            <div className="default-screen__recent-grid">
              {sessions.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  className="default-screen__recent-card"
                  onClick={() => onSelectSession(s)}
                >
                  <div className="default-screen__recent-card-body">
                    <span className="default-screen__recent-title">
                      {s.title}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </main>
  );
};

