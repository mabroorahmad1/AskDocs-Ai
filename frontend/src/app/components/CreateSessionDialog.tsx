import React from "react";
import { Plus } from "lucide-react";
import { Button } from "@/shared/ui/Button";

export interface CreateSessionDialogProps {
  dialogRef: React.RefObject<HTMLDialogElement>;
  titleValue: string;
  onTitleChange: (val: string) => void;
  onSubmit: (e: React.FormEvent) => Promise<void>;
  onCancel: () => void;
  creating: boolean;
}

export const CreateSessionDialog: React.FC<CreateSessionDialogProps> = ({
  dialogRef,
  titleValue,
  onTitleChange,
  onSubmit,
  onCancel,
  creating,
}) => {
  return (
    <dialog
      ref={dialogRef}
      className="dialog"
      aria-labelledby="create-session-dialog-title"
    >
      <form onSubmit={onSubmit}>
        <h2 id="create-session-dialog-title" className="dialog__title">
          Create new session
        </h2>
        <p className="dialog__body">
          Enter a session name to start an isolated, in-memory workspace.
        </p>
        <div className="dialog__form-group">
          <input
            type="text"
            placeholder="Session name"
            aria-label="Session name"
            value={titleValue}
            onChange={(e) => onTitleChange(e.target.value)}
            className="input input--lg"
            autoFocus
          />
        </div>
        <div className="dialog__actions">
          <Button
            type="button"
            variant="secondary"
            onClick={onCancel}
            disabled={creating}
          >
            Cancel
          </Button>
          <Button type="submit" variant="primary" loading={creating}>
            <Plus size={16} aria-hidden="true" />
            <span>Create session</span>
          </Button>
        </div>
      </form>
    </dialog>
  );
};

