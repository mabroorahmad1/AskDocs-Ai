import React, { useState } from "react";
import { Check, Eye, EyeOff, KeyRound, Lock, X } from "lucide-react";
import { Button } from "@/shared/ui/Button";
import { changePasswordApi } from "@/features/auth";

export interface ChangePasswordDialogProps {
  dialogRef: React.RefObject<HTMLDialogElement>;
  onClose: () => void;
}

export const ChangePasswordDialog: React.FC<ChangePasswordDialogProps> = ({
  dialogRef,
  onClose,
}) => {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const resetForm = (): void => {
    setError(null);
    setSuccess(null);
    setCurrentPassword("");
    setNewPassword("");
    setConfirmPassword("");
    setShowCurrentPassword(false);
    setShowNewPassword(false);
    setShowConfirmPassword(false);
  };

  const handleClose = (): void => {
    resetForm();
    onClose();
  };

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    if (!currentPassword) {
      setError("Please enter your current password.");
      return;
    }
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await changePasswordApi({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setSuccess(res.message || "Password changed successfully.");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setTimeout(() => {
        handleClose();
      }, 1600);
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message
          ? err.message
          : "Failed to change password. Please check your credentials.";
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <dialog
      ref={dialogRef}
      className="dialog profile-password-dialog"
      onClose={handleClose}
    >
      <div className="dialog__header">
        <div className="dialog__header-title-wrap">
          <div className="dialog__icon-badge" aria-hidden="true">
            <KeyRound size={16} />
          </div>
          <h2 className="dialog__title">Change password</h2>
        </div>
        <button
          type="button"
          className="dialog__close-btn"
          onClick={handleClose}
          title="Close dialog"
          aria-label="Close dialog"
        >
          <X size={16} aria-hidden="true" />
        </button>
      </div>

      <p className="dialog__subtitle">
        Enter your current password and choose a strong new password with at
        least 8 characters.
      </p>

      <form onSubmit={handleSubmit} className="dialog__form">
        {error && (
          <div className="alert alert--danger" role="alert">
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="alert alert--success" role="status">
            <Check size={16} aria-hidden="true" />
            <span>{success}</span>
          </div>
        )}

        <div className="profile-form-group">
          <label htmlFor="dialog-current-password" className="profile-label">
            Current password
          </label>
          <div className="profile-input-wrap">
            <input
              id="dialog-current-password"
              type={showCurrentPassword ? "text" : "password"}
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Enter current password"
              autoComplete="current-password"
              required
              className="input profile-input"
            />
            <button
              type="button"
              className="profile-input-toggle"
              onClick={() => setShowCurrentPassword((prev) => !prev)}
              title={showCurrentPassword ? "Hide password" : "Show password"}
              aria-label={
                showCurrentPassword ? "Hide password" : "Show password"
              }
            >
              {showCurrentPassword ? <EyeOff size={15} /> : <Eye size={15} />}
            </button>
          </div>
        </div>

        <div className="profile-form-group">
          <label htmlFor="dialog-new-password" className="profile-label">
            New password
          </label>
          <div className="profile-input-wrap">
            <input
              id="dialog-new-password"
              type={showNewPassword ? "text" : "password"}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Min 8 characters"
              autoComplete="new-password"
              minLength={8}
              required
              className="input profile-input"
            />
            <button
              type="button"
              className="profile-input-toggle"
              onClick={() => setShowNewPassword((prev) => !prev)}
              title={showNewPassword ? "Hide password" : "Show password"}
              aria-label={showNewPassword ? "Hide password" : "Show password"}
            >
              {showNewPassword ? <EyeOff size={15} /> : <Eye size={15} />}
            </button>
          </div>
        </div>

        <div className="profile-form-group">
          <label htmlFor="dialog-confirm-password" className="profile-label">
            Confirm new password
          </label>
          <div className="profile-input-wrap">
            <input
              id="dialog-confirm-password"
              type={showConfirmPassword ? "text" : "password"}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Repeat new password"
              autoComplete="new-password"
              minLength={8}
              required
              className="input profile-input"
            />
            <button
              type="button"
              className="profile-input-toggle"
              onClick={() => setShowConfirmPassword((prev) => !prev)}
              title={showConfirmPassword ? "Hide password" : "Show password"}
              aria-label={
                showConfirmPassword ? "Hide password" : "Show password"
              }
            >
              {showConfirmPassword ? <EyeOff size={15} /> : <Eye size={15} />}
            </button>
          </div>
        </div>

        <div className="dialog__actions">
          <Button
            type="button"
            variant="ghost"
            onClick={handleClose}
            disabled={submitting}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            variant="primary"
            loading={submitting}
            disabled={
              submitting || !currentPassword || !newPassword || !confirmPassword
            }
          >
            <Lock size={14} aria-hidden="true" />
            Update password
          </Button>
        </div>
      </form>
    </dialog>
  );
};

