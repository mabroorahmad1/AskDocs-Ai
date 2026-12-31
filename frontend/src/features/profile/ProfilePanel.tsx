import React, { useEffect, useRef, useState } from "react";
import { ChevronRight, KeyRound, Lock, LogOut, ShieldCheck } from "lucide-react";
import { Sheet } from "@/shared/ui/Sheet";
import { Button } from "@/shared/ui/Button";
import { User } from "@/features/auth";
import { UsageMeResponse, getMyUsageApi } from "@/features/usage";
import { ProfileQuotaSection } from "./ProfileQuotaSection";
import { ChangePasswordDialog } from "./ChangePasswordDialog";

export interface ProfilePanelProps {
  open: boolean;
  currentUser: User;
  onClose: () => void;
  onLogout?: () => void;
}

export const ProfilePanel: React.FC<ProfilePanelProps> = ({
  open,
  currentUser,
  onClose,
  onLogout,
}) => {
  const [usage, setUsage] = useState<UsageMeResponse | null>(null);
  const [loadingUsage, setLoadingUsage] = useState<boolean>(false);
  const passwordDialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (!open) {
      passwordDialogRef.current?.close();
      return;
    }

    setLoadingUsage(true);
    getMyUsageApi()
      .then((data) => setUsage(data))
      .catch(() => setUsage(null))
      .finally(() => setLoadingUsage(false));
  }, [open]);

  const getUserInitials = (): string => {
    const source = (currentUser.display_name || currentUser.email || "U").trim();
    const parts = source.split(/\s+/).filter(Boolean);
    if (parts.length >= 2) {
      return `${parts[0].charAt(0)}${parts[1].charAt(0)}`.toUpperCase();
    }
    return source.slice(0, 2).toUpperCase();
  };

  const userInitial = getUserInitials();

  return (
    <>
      <Sheet open={open} onClose={onClose} title="Profile and account">
        <div className="profile-container">
          <section
            className="profile-section profile-card"
            aria-labelledby="profile-info-heading"
          >
            <div className="profile-avatar-wrap">
              <div className="profile-avatar" aria-hidden="true">
                {userInitial}
              </div>
              <div className="profile-details">
                <h2 id="profile-info-heading" className="profile-name">
                  {currentUser.display_name || "AskDocs User"}
                </h2>
                <span className="profile-email">{currentUser.email}</span>
                <div className="profile-badge">
                  <ShieldCheck size={13} aria-hidden="true" />
                  <span>Verified account &bull; {currentUser.role}</span>
                </div>
              </div>
              {onLogout && (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    onClose();
                    onLogout();
                  }}
                  className="profile-logout-btn"
                  title="Sign out of AskDocs"
                  aria-label="Log out"
                >
                  <LogOut size={14} aria-hidden="true" />
                  <span>Log out</span>
                </Button>
              )}
            </div>
          </section>

          <ProfileQuotaSection usage={usage} loadingUsage={loadingUsage} />

          <section
            className="profile-section"
            aria-labelledby="profile-security-heading"
          >
            <h3
              id="profile-security-heading"
              className="profile-section__title"
            >
              <Lock size={15} aria-hidden="true" />
              Security
            </h3>

            <div className="profile-security-card">
              <div className="profile-security-info">
                <div className="profile-security-title">Password</div>
                <div className="profile-security-desc">
                  Update your password to keep your AskDocs workspace secure.
                </div>
              </div>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => passwordDialogRef.current?.showModal()}
                className="profile-security-shortcut-btn"
              >
                <KeyRound size={14} aria-hidden="true" />
                <span>Change password</span>
                <ChevronRight size={13} aria-hidden="true" />
              </Button>
            </div>
          </section>
        </div>
      </Sheet>

      <ChangePasswordDialog
        dialogRef={passwordDialogRef}
        onClose={() => passwordDialogRef.current?.close()}
      />
    </>
  );
};
