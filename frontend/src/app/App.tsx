import React from "react";
import { LoginPage, useCurrentUser } from "@/features/auth";
import { WorkspacePage } from "./WorkspacePage";

export const App: React.FC = () => {
  const { user, loading, setUser, logout } = useCurrentUser();

  if (loading) {
    return (
      <div className="boot-screen" role="status" aria-label="Loading workspace">
        <div className="boot-screen__inner">
          <div className="sidebar__brand">
            <img
              src="/logo-mark.png"
              alt=""
              className="brand-mark-img"
              aria-hidden="true"
            />
            <span className="brand-name">AskDocs</span>
          </div>
          <div className="progress-line" aria-hidden="true">
            <div className="progress-line__bar" />
          </div>
        </div>
      </div>
    );
  }

  if (!user) {
    return <LoginPage onLoginSuccess={setUser} />;
  }

  return <WorkspacePage currentUser={user} onLogout={logout} />;
};
